# Building an Order Model with Records, Validation, and Defensive Copies

> **Chapter:** Integrated Practice  
> **Module:** `JAVA_VERSION_JAVA16` — applying records in modern Java data modeling. This practice builds an order consisting of currency, order lines, and status; it uses compact constructors to protect invariants, defensive copies to prevent external collection mutation, and methods that create new values following value semantics.

## Practice Objectives

After this lesson, you will be able to:

- Choose records for data types that represent values and immutable data.
- Design small records with clear responsibilities: `Money`, `OrderLine`, and `Order`.
- Use compact canonical constructors to validate and normalize input data.
- Protect order invariants such as positive quantities, non-empty order line lists, and consistent currency.
- Use `List.copyOf` and `Map.copyOf` to create snapshots that cannot be modified externally.
- Understand the limits of shallow defensive copies and the role of immutable elements.
- Compute subtotals, totals, and create new order states without mutating the current object.
- Write unit tests for validation, defensive copies, and calculations.
- Identify cases where records do not automatically provide deep immutability.

## 1. Problem Statement: Modeling an Order

A sales system needs to represent an order consisting of an order ID, customer, creation timestamp, list of order lines, notes, and status. Each order line has a product code, description, quantity, and unit price.

We want the model to enforce the following rules:

1. An order must have a valid ID and customer.
2. An order must have at least one order line.
3. The quantity of each order line must be greater than 0.
4. The unit price must not be negative and must have a currency.
5. All order lines in the same order must use the same currency.
6. The list of order lines and the map of notes must not be modified through input references or accessors.
7. The total amount must be calculated from the current order lines.
8. When changing status, create a new order with the rest of the data unchanged.

This problem fits records well because the data types primarily describe values. Records provide constructors, accessors, `equals`, `hashCode`, and `toString` based on their components, reducing boilerplate code. Since Java 16, records are a finalized language feature and continue to be used in modern Java.

## 2. Choosing Records for the Value Model

A record is appropriate when an object is defined primarily by its component data and does not require separate identity or mutable state after creation.

In this lesson:

| Type | Data | Responsibility |
| --- | --- | --- |
| `Money` | Amount and currency | Protect valid monetary values, add and multiply amounts |
| `OrderLine` | Product, quantity, unit price | Validate order line and compute subtotal |
| `Order` | Order ID, customer, timestamp, order lines, notes, status | Protect order-wide invariants and compute total |
| `OrderStatus` | Order status | Finite set of status values |

Records do not replace every class. If an object needs mutable internal state, resource management, its own identity, or inheritance from another class, a regular class may be more suitable.

A record is `final`, cannot extend another class, and its components correspond to `private final` fields. However, `final` only fixes the component reference; it does not automatically make the referenced object immutable.

## 3. Compact Canonical Constructors for Protecting Invariants

A record has a canonical constructor that accepts its components in the exact order they are declared. With a compact constructor, you do not need to rewrite the parameter list or assign each field manually:

```java
record ProductCode(String value) {
    ProductCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Product code must not be blank"
            );
        }

        value = value.trim();
    }
}
```

Inside a compact constructor:

- Component names are used as constructor parameters.
- You can validate, reject, or normalize parameters.
- You can reassign parameters, such as `value = value.trim()`.
- After the constructor body finishes normally, Java automatically assigns the final parameter values to the corresponding fields.
- Do not write `this.value = value` in a compact constructor.

If validation fails, the constructor throws an exception and the object is not created. Therefore, other methods can rely on the invariants established when the object exists.

Do not place validation only in setters or at the UI layer. Data may be created from an API, message queue, database mapper, or test. The constructor is the right boundary to protect a value object's invariants.

## 4. Building the Money Record

`Money` holds a `BigDecimal` and a `Currency`. Both are immutable types, making them suitable as record components.

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

record Money(BigDecimal amount, Currency currency) {

    Money {
        amount = Objects.requireNonNull(amount, "amount");
        currency = Objects.requireNonNull(currency, "currency");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                    "Money amount must not be negative"
            );
        }
    }

    Money add(Money other) {
        Objects.requireNonNull(other, "other");

        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Cannot add different currencies"
            );
        }

        return new Money(amount.add(other.amount), currency);
    }

    Money multiply(int factor) {
        if (factor < 0) {
            throw new IllegalArgumentException(
                    "Factor must not be negative"
            );
        }

        return new Money(
                amount.multiply(BigDecimal.valueOf(factor)),
                currency
        );
    }
}
```

Design decisions:

- `amount` must not be null or negative.
- `currency` must not be null.
- Do not add two values with different currencies.
- Addition and multiplication return a new `Money`; they do not mutate the current object.
- Do not automatically round or change scale in the constructor.

`BigDecimal` has an `equals` rule that considers both value and scale. For example, `new BigDecimal("10.0")` is not equal to `new BigDecimal("10.00")` according to `equals`, even though `compareTo` returns 0. A monetary system needs to explicitly decide scale and rounding rules according to business logic; do not normalize arbitrarily without a defined policy.

## 5. Building the OrderLine Record

An order line needs a product code, description, quantity, and unit price.

```java
import java.util.Objects;

record OrderLine(
        String productCode,
        String description,
        int quantity,
        Money unitPrice
) {

    OrderLine {
        if (productCode == null || productCode.isBlank()) {
            throw new IllegalArgumentException(
                    "Product code must not be blank"
            );
        }

        productCode = productCode.trim();

        if (description == null || description.isBlank()) {
            throw new IllegalArgumentException(
                    "Description must not be blank"
            );
        }

        description = description.trim();

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than zero"
            );
        }

        unitPrice = Objects.requireNonNull(
                unitPrice,
                "unitPrice"
        );
    }

    Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}
```

`OrderLine` validates data immediately upon creation. `subtotal()` simply performs multiplication and returns a new `Money`.

Because `String` and `Money` are immutable, this record does not need defensive copies for its components. If a component is a mutable object, a separate protection strategy is needed.

## 6. Building the Order Record with Defensive Copies

`Order` contains two collections: `List<OrderLine>` and `Map<String, String>`. If only the input references are assigned, code calling the constructor could still modify the order data after creating the object:

```java
List<OrderLine> lines = new ArrayList<>();
Order order = new Order(/* ... */, lines, /* ... */);

lines.clear(); // Could mutate the data inside order
```

To prevent this, create unmodifiable snapshots in the compact constructor using `List.copyOf` and `Map.copyOf`.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Currency;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

record Order(
        UUID id,
        String customerId,
        Instant createdAt,
        List<OrderLine> lines,
        Map<String, String> notes,
        OrderStatus status
) {

    Order {
        id = Objects.requireNonNull(id, "id");

        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "Customer ID must not be blank"
            );
        }
        customerId = customerId.trim();

        createdAt = Objects.requireNonNull(
                createdAt,
                "createdAt"
        );

        lines = List.copyOf(
                new ArrayList<>(
                        Objects.requireNonNull(lines, "lines")
                )
        );

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "Order must contain at least one line"
            );
        }

        notes = Map.copyOf(
                new HashMap<>(
                        Objects.requireNonNull(notes, "notes")
                )
        );

        status = Objects.requireNonNull(status, "status");

        Currency orderCurrency =
                lines.get(0).unitPrice().currency();

        for (OrderLine line : lines) {
            if (!orderCurrency.equals(
                    line.unitPrice().currency()
            )) {
                throw new IllegalArgumentException(
                        "All order lines must use the same currency"
                );
            }
        }
    }

    Money total() {
        BigDecimal amount = lines.stream()
                .map(OrderLine::subtotal)
                .map(Money::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        Currency currency =
                lines.get(0).unitPrice().currency();

        return new Money(amount, currency);
    }

    Order withStatus(OrderStatus newStatus) {
        return new Order(
                id,
                customerId,
                createdAt,
                lines,
                notes,
                newStatus
        );
    }
}
```

Constructor responsibilities:

1. Validate ID, customer, timestamp, and status.
2. Create an independent, unmodifiable copy of the order line list.
3. Reject empty orders.
4. Create an independent, unmodifiable copy of the notes map.
5. Verify that all order lines use the same currency.

`new ArrayList<>(lines)` and `new HashMap<>(notes)` create copies from the source collections; `List.copyOf` and `Map.copyOf` create unmodifiable collections to store in the record. This combination also avoids depending on a source collection that is merely an unmodifiable view of another mutable structure.

The `List.copyOf` and `Map.copyOf` factory methods have existed since before Java 16 and remain the right APIs in modern Java. They reject null elements or null keys/values with a `NullPointerException`.

`Map.copyOf` does not guarantee preserving the iteration order of the source map. In this model, notes do not require ordering. If business logic needs insertion order preserved, copy into a `LinkedHashMap` and wrap the copy with `Collections.unmodifiableMap`.

The components `OrderLine`, `String`, `UUID`, `Instant`, and `Money` are all immutable in this model. Therefore, shallow defensive copies of the collections are sufficient for the chosen structure.

## 7. Why Are Defensive Copies Needed in the Constructor?

If you only declare a component of type `List<OrderLine>`, the record keeps a reference to the passed-in list. `final` does not prevent external code from modifying the list's contents.

Unsafe example:

```java
record UnsafeOrder(List<OrderLine> lines) {
    UnsafeOrder {
        Objects.requireNonNull(lines);
    }
}
```

Calling code can modify the list after creation:

```java
List<OrderLine> source = new ArrayList<>();
UnsafeOrder order = new UnsafeOrder(source);

source.add(newLine); // Contents of order.lines() change as well
```

Safe version creates a snapshot:

```java
record SafeOrder(List<OrderLine> lines) {
    SafeOrder {
        lines = List.copyOf(new ArrayList<>(lines));
    }
}
```

After creating `SafeOrder`, adding or removing elements on `source` does not change the collection stored in the record. The `lines()` accessor also returns an unmodifiable collection.

Defensive copying in the constructor and returning an unmodifiable collection address two different mutation paths:

- Copying in the constructor prevents the caller from mutating the object through the source collection.
- An unmodifiable collection prevents the caller from mutating the object through the accessor.

If you only copy with `new ArrayList<>(lines)`, the caller can no longer affect it via the source list, but can still call `order.lines().clear()`. If you only wrap the source list with `Collections.unmodifiableList(lines)`, the caller can still mutate the original list. Combining an independent copy with an immutable collection solves both for the stored collection.

## 8. Defensive Copies Are Shallow, Not Automatically Deeply Immutable

`List.copyOf` only protects the collection structure. It does not clone each element.

Example:

```java
record Basket(List<StringBuilder> items) {
    Basket {
        items = List.copyOf(new ArrayList<>(items));
    }
}
```

The caller cannot add or remove elements in `items()`, but can still mutate a `StringBuilder` already inside the list:

```java
StringBuilder label = new StringBuilder("Book");
Basket basket = new Basket(List.of(label));

label.append(" revised");
// basket.items().get(0) also observes the change
```

There are three ways to handle this:

- Prefer components of immutable types such as `String`, `BigDecimal`, `Instant`, enums, or records containing only immutable components.
- If accepting a mutable type is necessary, copy each element into an immutable representation in the constructor.
- If a mutable type must be stored, copy on input and on return from the accessor; also consider `equals`/`hashCode` under value semantics.

Example of a record containing a byte array:

```java
record Payload(byte[] content) {

    Payload {
        content = Objects.requireNonNull(content).clone();
    }

    @Override
    public byte[] content() {
        return content.clone();
    }
}
```

The constructor clones the input array; the accessor returns a clone so the caller cannot mutate internal state. However, the default `equals` and `hashCode` of a record do not compare array contents by value, instead relying on array object semantics. If value equality is needed for arrays, appropriate `equals` and `hashCode` implementations must be provided or a different representation used.

For the order model, choosing `List<OrderLine>` and `Map<String, String>` with immutable elements avoids writing complex deep-copy logic.

## 9. Creating a New State Instead of Mutating the Record

Records do not provide setters and their components are final. When transitioning an order from `DRAFT` to `CONFIRMED`, the `withStatus` method creates a new record:

```java
Order confirmed = draftOrder.withStatus(OrderStatus.CONFIRMED);
```

Both objects share the same ID, customer, timestamp, order lines, and notes, but have different statuses. `draftOrder` retains its original state.

Enum:

```java
enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
```

This is how changes are represented under value semantics. If the system needs to control state transitions, those rules can be placed in domain methods:

```java
Order confirm() {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException(
                "Only a draft order can be confirmed"
        );
    }

    return withStatus(OrderStatus.CONFIRMED);
}
```

In a larger system, this can be extended to methods like `cancel()`, `ship()`, or `complete()` with explicit state transition conditions. Do not let external code construct invalid states directly.

## 10. Complete Program

Place the following declarations in `OrderDemo.java`. Only `OrderDemo` is public; the remaining records and enum are top-level package-private so the example can compile in a single file.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Currency;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

public class OrderDemo {

    public static void main(String[] args) {
        Currency vnd = Currency.getInstance("VND");

        List<OrderLine> draftLines = new ArrayList<>();
        draftLines.add(new OrderLine(
                "BK-101",
                "Java Programming",
                2,
                new Money(new BigDecimal("150000"), vnd)
        ));
        draftLines.add(new OrderLine(
                "BK-205",
                "Clean Code",
                1,
                new Money(new BigDecimal("250000"), vnd)
        ));

        Map<String, String> draftNotes = new HashMap<>();
        draftNotes.put("channel", "web");
        draftNotes.put("promotion", "WELCOME");

        Order draftOrder = new Order(
                UUID.randomUUID(),
                "CUS-1042",
                Instant.now(),
                draftLines,
                draftNotes,
                OrderStatus.DRAFT
        );

        // Mutate source collections after creating the order.
        draftLines.clear();
        draftNotes.put("channel", "modified");

        System.out.println(
                "Line count: " + draftOrder.lines().size()
        );
        System.out.println(
                "Channel: " + draftOrder.notes().get("channel")
        );
        System.out.println(
                "Total: " + draftOrder.total().amount()
                        + " " + draftOrder.total().currency()
        );

        // Accessor returns an unmodifiable collection.
        try {
            draftOrder.lines().clear();
        } catch (UnsupportedOperationException expected) {
            System.out.println("Order lines are unmodifiable");
        }

        Order confirmedOrder = draftOrder.confirm();

        System.out.println(
                "Draft status: " + draftOrder.status()
        );
        System.out.println(
                "Confirmed status: " + confirmedOrder.status()
        );
    }
}

record Money(BigDecimal amount, Currency currency) {

    Money {
        amount = Objects.requireNonNull(amount, "amount");
        currency = Objects.requireNonNull(currency, "currency");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                    "Money amount must not be negative"
            );
        }
    }

    Money add(Money other) {
        Objects.requireNonNull(other, "other");

        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Cannot add different currencies"
            );
        }

        return new Money(amount.add(other.amount), currency);
    }

    Money multiply(int factor) {
        if (factor < 0) {
            throw new IllegalArgumentException(
                    "Factor must not be negative"
            );
        }

        return new Money(
                amount.multiply(BigDecimal.valueOf(factor)),
                currency
        );
    }
}

record OrderLine(
        String productCode,
        String description,
        int quantity,
        Money unitPrice
) {

    OrderLine {
        if (productCode == null || productCode.isBlank()) {
            throw new IllegalArgumentException(
                    "Product code must not be blank"
            );
        }
        productCode = productCode.trim();

        if (description == null || description.isBlank()) {
            throw new IllegalArgumentException(
                    "Description must not be blank"
            );
        }
        description = description.trim();

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than zero"
            );
        }

        unitPrice = Objects.requireNonNull(
                unitPrice,
                "unitPrice"
        );
    }

    Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}

record Order(
        UUID id,
        String customerId,
        Instant createdAt,
        List<OrderLine> lines,
        Map<String, String> notes,
        OrderStatus status
) {

    Order {
        id = Objects.requireNonNull(id, "id");

        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "Customer ID must not be blank"
            );
        }
        customerId = customerId.trim();

        createdAt = Objects.requireNonNull(
                createdAt,
                "createdAt"
        );

        lines = List.copyOf(
                new ArrayList<>(
                        Objects.requireNonNull(lines, "lines")
                )
        );

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "Order must contain at least one line"
            );
        }

        notes = Map.copyOf(
                new HashMap<>(
                        Objects.requireNonNull(notes, "notes")
                )
        );

        status = Objects.requireNonNull(status, "status");

        Currency orderCurrency =
                lines.get(0).unitPrice().currency();

        for (OrderLine line : lines) {
            if (!orderCurrency.equals(
                    line.unitPrice().currency()
            )) {
                throw new IllegalArgumentException(
                        "All order lines must use the same currency"
                );
            }
        }
    }

    Money total() {
        BigDecimal amount = lines.stream()
                .map(OrderLine::subtotal)
                .map(Money::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        Currency currency =
                lines.get(0).unitPrice().currency();

        return new Money(amount, currency);
    }

    Order withStatus(OrderStatus newStatus) {
        return new Order(
                id,
                customerId,
                createdAt,
                lines,
                notes,
                newStatus
        );
    }

    Order confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only a draft order can be confirmed"
            );
        }

        return withStatus(OrderStatus.CONFIRMED);
    }
}

enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
```

## 11. Compiling and Running

Records have been an official feature since Java 16. You can compile the example with JDK 16 or later:

```bash
mkdir -p out
javac --release 16 -d out OrderDemo.java
java -cp out OrderDemo
```

`--release 16` instructs the compiler to check source/API compatibility against Java 16. If using JDK 16 directly, you can omit `--release 16`.

Sample output:

```text
Line count: 2
Channel: web
Total: 550000 VND
Order lines are unmodifiable
Draft status: DRAFT
Confirmed status: CONFIRMED
```

The two order lines have subtotals of 300000 VND and 250000 VND respectively. The order total is 550000 VND. After clearing `draftLines` and modifying `draftNotes`, the snapshots inside `draftOrder` still retain the original data.

## 12. Writing Unit Tests for Validation and Defensive Copies

The example below uses JUnit Jupiter. The tests focus on the domain model's contract rather than checking implementation details.

Place `OrderTest.java` in the same package as the model records. The main example above uses the default package; real projects should explicitly declare a package for both source and test files.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Currency;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;

class OrderTest {

    private static final Currency VND =
            Currency.getInstance("VND");

    private static OrderLine line(
            String code,
            int quantity,
            String amount
    ) {
        return new OrderLine(
                code,
                code + " description",
                quantity,
                new Money(new BigDecimal(amount), VND)
        );
    }

    private static Order order(
            List<OrderLine> lines,
            Map<String, String> notes
    ) {
        return new Order(
                UUID.randomUUID(),
                "CUS-42",
                Instant.parse("2026-01-10T08:00:00Z"),
                lines,
                notes,
                OrderStatus.DRAFT
        );
    }

    @Test
    void copiesInputCollections() {
        List<OrderLine> sourceLines = new ArrayList<>();
        sourceLines.add(line("BK-1", 2, "100000"));

        Map<String, String> sourceNotes = new HashMap<>();
        sourceNotes.put("channel", "web");

        Order order = order(sourceLines, sourceNotes);

        sourceLines.clear();
        sourceNotes.put("channel", "changed");

        assertEquals(1, order.lines().size());
        assertEquals("web", order.notes().get("channel"));
    }

    @Test
    void exposesUnmodifiableCollections() {
        Order order = order(
                List.of(line("BK-1", 1, "100000")),
                Map.of("channel", "web")
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> order.lines().clear()
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> order.notes().put("source", "mobile")
        );
    }

    @Test
    void rejectsInvalidQuantity() {
        assertThrows(
                IllegalArgumentException.class,
                () -> line("BK-1", 0, "100000")
        );
    }

    @Test
    void rejectsEmptyOrder() {
        assertThrows(
                IllegalArgumentException.class,
                () -> order(List.of(), Map.of())
        );
    }

    @Test
    void rejectsMixedCurrencies() {
        OrderLine vndLine = line("BK-1", 1, "100000");

        OrderLine usdLine = new OrderLine(
                "BK-2",
                "USD item",
                1,
                new Money(
                        new BigDecimal("10.00"),
                        Currency.getInstance("USD")
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> order(
                        List.of(vndLine, usdLine),
                        Map.of()
                )
        );
    }

    @Test
    void calculatesOrderTotal() {
        Order order = order(
                List.of(
                        line("BK-1", 2, "100000"),
                        line("BK-2", 1, "250000")
                ),
                Map.of()
        );

        assertEquals(
                new BigDecimal("450000"),
                order.total().amount()
        );

        assertEquals(VND, order.total().currency());
    }

    @Test
    void confirmationCreatesNewOrder() {
        Order draft = order(
                List.of(line("BK-1", 1, "100000")),
                Map.of()
        );

        Order confirmed = draft.confirm();

        assertEquals(OrderStatus.DRAFT, draft.status());
        assertEquals(OrderStatus.CONFIRMED, confirmed.status());
        assertEquals(draft.id(), confirmed.id());
    }
}
```

The tests verify:

- Mutating the source collections does not affect the created order.
- Accessors do not allow mutating the collections.
- The constructor rejects invalid quantities and empty orders.
- The constructor rejects order lines using different currencies.
- The total amount is calculated correctly.
- Transitioning status creates a new object and keeps the old object unchanged.

## 13. Common Design Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Using `final List` without copying | Callers can still modify list contents | Create a copy and use `List.copyOf` |
| Using only `Collections.unmodifiableList(source)` | Callers can still mutate the source list | Copy first before exposing the collection |
| Assuming records make every component immutable | Mutable components can still be mutated | Choose immutable types or deep defensive copies |
| Copying only in the constructor | Accessors may expose a mutable collection | Use immutable collections or copy on return |
| Validating only in the UI | APIs or internal code can create invalid data | Enforce invariants in the constructor |
| Allowing quantity equal to 0 | Order line has no business meaning | Check `quantity > 0` |
| Adding money with different currencies | Total amount has wrong unit | Validate currency before addition |
| Using `double` for money | Floating-point representation inaccuracy | Use `BigDecimal` with an explicit scale policy |
| Using `BigDecimal.equals` for numeric equality | Different scales cause equality to differ | Use `compareTo` when numeric value comparison is needed |
| Trying to mutate a record after creation | Goes against value semantics | Create a new record via domain methods |

## 14. Practice Exercises

### Exercise 1: Create a Dedicated Identifier Type

Create a record `OrderId(UUID value)` and validate that `value` is non-null. Update `Order` to use `OrderId` instead of `UUID` directly.

**Expected result:** A `CustomerId` or an out-of-context UUID cannot be accidentally passed to `Order`'s constructor if the system defines dedicated ID types.

### Exercise 2: Add a Note Without Mutating the Old Order

Write a `withNote(String key, String value)` method that returns a new `Order`. The method must reject blank keys, copy the current notes map, add the key/value pair to the copy, and call the constructor to create the new order.

**Expected result:** The new order has the additional note; `notes()` on the original order remains unchanged. The copy must still go through the constructor so invariants are validated centrally.

### Exercise 3: Validate Discount Rules

Add a `discount` component of type `Money` to the order. Ensure the discount has the same currency as the total and does not exceed the total line amount.

**Expected result:** The constructor rejects negative discounts, mismatched currencies, or discounts larger than the subtotal. Add tests for both valid and invalid cases.

### Exercise 4: Demonstrate Shallow Defensive Copy

Create a test record containing `List<StringBuilder>`, copy the list in the constructor, and then mutate one `StringBuilder` externally.

**Expected result:** Elements cannot be added or removed via the list accessor, yet the `StringBuilder` contents still change. Then replace the component with `List<String>` or copy each element to an immutable type to eliminate the indirect mutation path.

### Exercise 5: Test State Transitions

Write a `cancel()` method that only allows cancelling orders in `DRAFT` or `CONFIRMED` status. Other statuses must throw `IllegalStateException`.

**Expected result:** The method returns a new order in `CANCELLED` status; the original order remains unchanged. Include tests for each input status.

## 15. Extending the Practice

After completing the basic model, you can extend it according to business requirements:

- Add `discount` as `Money`, and validate that the discount does not exceed the subtotal.
- Add `shippingFee` and free-shipping rules.
- Add `OrderStatus` transitions such as `confirm`, `cancel`, `ship`, and `complete`.
- Add `OrderId` or `CustomerId` as dedicated records to avoid passing the wrong `String`.
- Add a `withNotes` method that returns a new order when updating notes.
- Add duplicate `productCode` checks if business rules require merging the same product into one line.
- Define scale and rounding policies per currency, instead of applying one global rounding rule.

If the system needs to store change history, treat each update as a new order value or a domain event. Records do not implement event sourcing by themselves, but their immutable structure makes storing snapshots and comparing states clear.

## 16. Model Review Checklist

Before using records as a domain model, verify:

- [ ] Can the components be represented as value data without needing mutable identity?
- [ ] Have all required components been checked for null?
- [ ] Have strings been checked for blank values and normalized if business rules require?
- [ ] Do quantities, monetary amounts, and statuses have clear invariants?
- [ ] Are input collections copied?
- [ ] Do accessors avoid exposing mutable collections?
- [ ] Are elements inside collections immutable?
- [ ] Do mutable types such as arrays, `Date`, or custom objects have two-way defensive copies?
- [ ] Are currency, scale, and rounding rules explicit?
- [ ] Do update methods return a new object without mutating the old object?
- [ ] Do unit tests check both input mutation and accessor mutation?

## Key Takeaways

Records are well-suited for representing value models such as `Money`, `OrderLine`, and `Order`. Compact canonical constructors are the place to enforce invariants immediately upon object creation. `List.copyOf` and `Map.copyOf` create unmodifiable collection snapshots, while immutable elements prevent indirect mutation of the model. Defensive copies of collections are shallow copies; mutable components must be deep-copied or replaced with immutable types. When changing state, create a new record via domain methods such as `confirm()` to leave the old object intact. Test validation, source collection mutation, accessors, and calculations to verify the model's contract.

## References

- [JEP 395 — Records](https://openjdk.org/jeps/395).
- [Java Language Specification — Java SE 16, Records](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html#jls-8.10).
- [Java API — List.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).
- [Java API — Map.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)).
- [Java API — BigDecimal](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html).
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/).
