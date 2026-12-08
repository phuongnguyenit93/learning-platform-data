# Identifying Entities, Value Objects, and Invariants to Protect

The business layer describes the concepts and rules that determine what the application is allowed to do. When building this layer, we need to recognize which objects have their own identity, which objects are defined solely by their values, and which conditions must always remain true throughout their lifecycle. Without distinguishing these three concepts, the business model easily degrades into a collection of data classes with getters/setters, while critical rules end up scattered across controllers, services, or database update statements.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module—learning to organize software using layered architecture—this lesson focuses on identifying and protecting core concepts in the business layer. Entity, value object, and invariant are concepts commonly used in Domain-Driven Design (DDD), but they can be applied selectively. Not every application needs a complex domain model or full DDD adoption.

## 1. Start from business rules and behaviors

When reading requirements, do not rush to turn every noun into a Java class. A sentence like "a customer creates an order containing products and pays in a currency" has many nouns, but not every noun corresponds to an entity.

Investigate:

- What actions does the user or system want to perform: create an order, add an item, place an order, cancel an order, or issue a refund?
- Which objects need to be identified across multiple reads and updates?
- Which values merely describe a characteristic at a point in time, without an independent lifecycle?
- Which conditions must hold before and after each action?
- Which rules depend only on data within a single object, and which rules require information from multiple objects or external systems?

For example, "an order cannot be placed if it has no order lines" is a rule discoverable from the place-order action. "The quantity in an order line must be greater than 0" is a constraint on line data. "A customer must have a stable identifier" suggests that a customer has its own identity. These findings help choose an appropriate model instead of relying solely on database table structure.

## 2. Entity: an object with identity across its lifecycle

An **entity** is an object distinguished by its identity. An entity's attributes can change, yet the entity remains the same business object.

For example:

- A customer remains the same customer when changing their name, email, or contact address.
- An order remains the same order when order lines are added, its status changes, or its shipping address is updated.
- An account remains the same account when its balance changes after a transaction.

Therefore, when comparing two entities, the primary question is usually "do they have the same identity?", not "are all current attributes identical?". If two reads return two different Java instances that both represent the order with ID `ORD-100`, they can be two representations of the same entity.

```java
public final class Customer {
    private final UUID id;
    private String displayName;
    private String email;

    public Customer(UUID id, String displayName, String email) {
        this.id = Objects.requireNonNull(id);
        changeContact(displayName, email);
    }

    public void changeContact(String displayName, String email) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Customer name is required");
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }
        this.displayName = displayName.trim();
        this.email = email.trim();
    }

    public UUID id() { return id; }
    public String displayName() { return displayName; }
    public String email() { return email; }

    @Override
    public boolean equals(Object other) {
        return this == other
            || other instanceof Customer customer && id.equals(customer.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

This example uses a UUID assigned when creating the customer and kept unchanged throughout its lifecycle. `equals` and `hashCode` are based on the ID, so changing the name or email does not alter identity. In real systems, how IDs are assigned and how unsaved entities are handled must be clearly defined; avoid using mutable fields as comparison keys.

Not every class with an `id` field is automatically an entity in the business sense. A DTO may have an ID for communication purposes, while an object used merely to group parameters may have no identity of its own. Consider the meaning of the ID: does it identify a concept with a lifecycle, or is it just a technical key?

### Business entity vs. JPA entity

In Java, the word "entity" also appears in Jakarta Persistence's `@Entity`. That annotation indicates that the class is mapped to an ORM storage mechanism. It does not by itself prove that the class properly models identity, behavior, and business rules.

A JPA class can be a business entity, or it can simply be a persistence structure. Conversely, a business model might have no JPA annotations and be mapped by a repository or adapter in the infrastructure layer. Distinguish the business concept from the storage choice.

## 3. Value object: defined by its values

A **value object** is an object without an independent identity in the model. Two value objects are considered equivalent when their constituent values are equal according to that type's rules.

Common examples:

- `Money`: amount and currency.
- `Address`: street, city, postal code, and country.
- `DateRange`: start date and end date.
- `Quantity`: numeric value and unit of measure.

If an order changes its shipping address from A to B, we generally do not need to preserve the "identity" of the old address object to say it is still the same address. We can replace the old value object with a new one. An address may be stored in a database, but being stored does not automatically make it an entity; the criterion remains identity and lifecycle in the domain.

Value objects should usually be *immutable*: once created, their internal values are not partially mutated. To get a different value, create a new object. Immutability makes comparison, sharing across objects, and testing predictable.

Example `Money`:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits < 0) {
            throw new IllegalArgumentException("Currency does not support standard fraction digits");
        }

        // Normalize scale to the currency's default number of fraction digits.
        amount = amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Cannot add two different currencies");
        }
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }
}
```

Because `Money` is a record, Java generates `equals` and `hashCode` from its components; the constructor normalizes scale so monetary values with the same currency precision are represented consistently. `RoundingMode.UNNECESSARY` causes values with too many decimal places to be rejected rather than silently rounded. Actual rounding policies can depend on business rules, currency, and accounting regulations; this example chooses rejection to make the contract explicit.

Do not impose a rule like "money can never be negative" on every `Money`: negative amounts can be valid in refunds or adjustment entries. If a particular use case only accepts positive amounts, place that constraint on an appropriate type or business action, such as `PaymentAmount` or a payment-collection operation.

### Comparing entity and value object

| Criterion | Entity | Value object |
|---|---|---|
| Identification | Stable identity | Set of constituent values |
| Comparison | Usually based on ID | Based on values |
| Changeability | Can change while remaining the same object | Usually replaced with a new instance |
| Lifecycle | Has independent meaning in the business | Usually depends on its owning entity or action |
| Examples | Customer, order, account | Money, shipping address, date range |

These are guiding criteria, not a rigid checklist. An address may be a value object in a sales system yet be managed as an entity in a postal system if each address has its own identity, history, and workflow. The role depends on the business context.

## 4. What is an invariant?

An **invariant** is a condition that must always hold true for an object or business boundary across all states the model permits. A valid action must keep invariants true after the action completes.

For example:

- The quantity of an order line must be greater than 0.
- Unit price must not be negative if sales policy forbids negative prices.
- Lines within the same order must use the same currency.
- An order can only be placed when it has at least one order line.
- A placed order cannot have lines added or removed through the normal workflow.
- The end date of a date range must not precede the start date.

Distinguish invariants from rules that apply only at a point in time. "Customers receive a 10% discount during this month's campaign" may be a time-dependent policy and campaign configuration. "The order total equals the sum of line subtotals under the chosen pricing rule" is a condition that must be kept consistent across order calculation and updates. A condition can be an invariant in one context yet merely a changeable policy in another.

### Scopes of invariants

1. **Invariant of a single value:** money must have a currency, quantity must be positive, a date range must have a valid order. Usually protected directly in the value object's constructor or factory.
2. **Invariant of an entity:** an entity must not transition into an invalid state—for example, a cancelled order cannot be placed again through the normal workflow.
3. **Invariant of a group of objects:** order lines in an order must share the same currency, have no duplicate products if policy requires, and only be editable while the order is in draft status. This group of objects is usually protected through a root object with authority to control changes.
4. **Conditions involving multiple entities or systems:** inventory must be sufficient, credit limit must remain available, promo code must still be valid. These conditions require coordinating queries, transactions, or external policies; a single entity cannot verify them purely from the data it holds in memory.

## 5. Placing invariants near the owner of data and behavior

If all fields are public or have arbitrary setters, any caller can create an invalid state. Instead, restrict how state changes and provide behaviors named in business terms.

The following example models `Order` as an entity and `OrderLine` as a value object. In this example, an order may have at most one line per product; if the business allows multiple lines for the same product, this rule must be changed.

```java
public record ProductId(UUID value) {
    public ProductId {
        Objects.requireNonNull(value, "value");
    }
}

public record OrderLine(ProductId productId, int quantity, Money unitPrice) {
    public OrderLine {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
        if (unitPrice.amount().signum() < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}
```

`OrderLine` is treated as a value object because it has no independent ID in this example; it is identified by product, quantity, and unit price within the context of the order. If an order line has its own workflow, is referenced independently, or has its own change history to track, the team can decide to model it as an entity. There is no single right answer for all systems.

The `Order` entity controls status and the collection of lines:

```java
public enum OrderStatus {
    DRAFT, PLACED, CANCELLED
}

public final class Order {
    private final UUID id;
    private OrderStatus status;
    private final List<OrderLine> lines = new ArrayList<>();

    public Order(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
        this.status = OrderStatus.DRAFT;
    }

    public void addLine(OrderLine line) {
        ensureDraft();
        Objects.requireNonNull(line, "line");

        if (!lines.isEmpty()) {
            Currency orderCurrency = lines.get(0).unitPrice().currency();
            if (!orderCurrency.equals(line.unitPrice().currency())) {
                throw new IllegalStateException("Order lines must use the same currency");
            }
        }

        boolean productAlreadyPresent = lines.stream()
            .anyMatch(existing -> existing.productId().equals(line.productId()));
        if (productAlreadyPresent) {
            throw new IllegalStateException("Product is already in the order");
        }

        lines.add(line);
    }

    public void place() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Cannot place an empty order");
        }
        status = OrderStatus.PLACED;
    }

    public UUID id() { return id; }
    public OrderStatus status() { return status; }
    public List<OrderLine> lines() { return List.copyOf(lines); }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Can only modify order in draft status");
        }
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || other instanceof Order order && id.equals(order.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

Invariants are protected through intentional entry points:

- `OrderLine` rejects non-positive quantities and negative prices upon creation.
- `addLine` allows modification only for draft orders, checks currency consistency, and prevents duplicate products per the example's policy.
- `place` forbids placing an empty order and transitions status through a named business action.
- `lines()` returns an unmodifiable copy of the internal list, preventing callers from adding or removing lines while bypassing checks.
- `Order` compares by stable ID, while `OrderLine` and `Money` compare by value.

In production software, domain exceptions with dedicated error codes can be used instead of `IllegalArgumentException` or `IllegalStateException`. Actions such as cancelling an order, changing quantity, and calculating totals also need to be defined according to real policies. This snippet illustrates where responsibilities live; it is not a complete order model.

## 6. Who protects which rules in a layered architecture?

Layering helps separate request intake, orchestration, rule enforcement, and persistence. Avoid stuffing all checks into one service class simply because it is convenient to call.

| Location | Typical Responsibility | Example |
|---|---|---|
| Presentation layer | Validate syntax, types, required fields, and transport contract | Is JSON parseable; is `quantity` an integer |
| Application layer | Orchestrate use case, load entities, call domain services, manage transactions | Load order and stock information, then request order placement |
| Entity / value object in business layer | Protect invariants owned by the object | Do not add lines to a placed order; Money does not add different currencies |
| Repository / data layer | Load and save state, execute queries and storage constraints | Save order in a transaction; lock or update stock via an appropriate mechanism |

For example, a request sending `quantity = -2` can be rejected at the DTO using `@Positive`. Yet the business layer still must enforce positive quantity in `OrderLine`, because `OrderLine` could be constructed from a queue consumer, an internal task, or another use case that does not go through the HTTP controller.

Conversely, checking "is there enough stock at placement time" cannot be solved solely by a DTO annotation or by inspecting a field inside `Order`. The application layer needs to coordinate with the inventory component and perform the operation within an appropriate transaction boundary. When concurrent requests exist, contention-control mechanisms such as conditional updates, appropriate locking, or version control are needed; reading stock first and writing later without protection can lead to overselling.

The application layer typically orchestrates, while entities and value objects protect rules tied to the state they own. For rules that do not naturally belong to a single entity, a domain service or domain policy can be used. Exact placement depends on system complexity and model structure.

## 7. Distinguishing domain invariants from database constraints

Databases can also protect data with `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys, and transactions. This is an important layer of defense, especially when multiple processes write data concurrently. However, storage constraints and domain invariants serve different purposes.

- Domain invariants express the meaning and valid conditions of business behaviors, usually using readable names and operations in code.
- Database constraints protect consistency where data is stored, even when writes happen outside the application.
- Transactions and concurrency mechanisms help protect conditions that must hold when multiple requests execute simultaneously.

For example, `CHECK (quantity > 0)` can prevent saving an order line with a negative quantity, but it does not explain why a placed order must not be modified. State-transition rules need to be modeled in entity behavior or use cases; storage constraints can add extra protection where expressible.

Do not rely solely on in-memory checks for rules vulnerable to concurrent writes or multiple write paths. Nor should all business meaning be moved into triggers or stored procedures, which makes rules hard to observe in the business layer. Choose multiple layers of protection based on risk and deployment architecture.

## 8. How to identify them in a real problem

You can follow this process when analyzing a use case:

1. **Read verbs before nouns.** Note actions like create, change, place, cancel, approve, pay. Actions often reveal which objects need behavior and state.
2. **Look for identity and lifecycle.** Ask whether the object needs to be referenced across multiple operations and has its own history or state. If yes, consider an entity.
3. **Look for descriptive values.** Ask whether two objects mean the same thing when their component values match, and whether they need separate IDs. If independent identity is not needed, consider a value object.
4. **Write down conditions that must always hold.** Phrase them as verifiable statements: "quantity is greater than 0," "a placed order accepts no new lines," "all lines use the same currency."
5. **Determine scope of ownership.** Does the condition belong to a single value, an entity, a group of objects, or multiple entities/systems? Place checks near the owner that has sufficient data and control.
6. **Identify the source of truth.** If a rule depends on inventory, limits, or external state, specify which component queries it and which mechanism protects correctness under concurrent updates.
7. **Check other entry points.** Do HTTP, message consumers, batch jobs, and internal commands all pass through the invariant enforcement point? If not, the rule can be bypassed.

A small tracking table helps the team align on decisions:

| Concept | Own Identity? | Changes Over Time? | Modeling Decision |
|---|---|---|---|
| Order | Yes, by order ID | Has status and order lines | Entity |
| Money | No, by amount and currency | Create a new value on change | Value object |
| Order line | No in simple example | Replaced with new value on edit | Value object owned by order |
| Product | Usually has its own product ID | Can change name or list price | Entity in product management context |

Decisions in this table only hold within the stated context. If an order line has its own ID, is refunded independently, or needs separate change history tracking, its role may differ.

## 9. Testing entities, value objects, and invariants

Core rules should have fast unit tests without booting Spring or a database. Test both valid cases and actions that must be rejected.

| Object / Action | Test Case | Expected Result |
|---|---|---|
| `Money` | Add two amounts of the same currency | Returns a new value object with the correct sum |
| `Money` | Add two different currencies | Rejected |
| `OrderLine` | Create a line with zero or negative quantity | Rejected |
| `Order` | Add a line with a different currency than existing lines | Rejected |
| `Order` | Place an order with no lines | Rejected |
| `Order` | Add a line after order is placed | Rejected |
| `Order` | Two instances with the same ID | Treated as the same entity per equality policy |
| `OrderLine` | Two instances with the same values | Treated as equal |

JUnit test example:

```java
@Test
void cannotPlaceAnEmptyOrder() {
    Order order = new Order(UUID.randomUUID());

    assertThrows(IllegalStateException.class, order::place);
}

@Test
void cannotAddLineAfterOrderIsPlaced() {
    Order order = new Order(UUID.randomUUID());
    Money price = new Money(
        new BigDecimal("120000"), Currency.getInstance("VND")
    );
    order.addLine(new OrderLine(new ProductId(UUID.randomUUID()), 1, price));
    order.place();

    OrderLine anotherLine = new OrderLine(
        new ProductId(UUID.randomUUID()), 1, price
    );
    assertThrows(IllegalStateException.class, () -> order.addLine(anotherLine));
}
```

Beyond unit tests, integration tests must verify that saving and reloading do not lose state or violate constraints. For rules involving concurrent transactions, appropriate integration tests are needed to verify that locking, conditional updates, or conflict handling actually work.

## 10. Practices that easily weaken the model

- **Turning every noun into an entity:** creating many classes with IDs but no meaningful identity or behavior, making the model heavy without protecting additional rules.
- **Using entities as data bags:** exposing public setters for every field so state can be mutated without checks.
- **Using mutable value objects:** callers hold references and mutate values in place, causing unexpected side effects in other objects. Prefer immutability.
- **Comparing entities by all attributes:** changing a name or status makes the entity appear to become a different object. Use stable identity according to the model's policy.
- **Treating JPA `@Entity` as the domain model:** ORM mapping does not automatically create business behaviors or invariants.
- **Putting all rules in application services:** multiple use cases may duplicate checks and another flow may forget to call the right service. Rules tied to an entity's or value object's state should be protected right there.
- **Putting every rule in the constructor:** conditions requiring external data or depending on multiple entities cannot be verified by a constructor alone. Distinguish intrinsic invariants from policies requiring coordination.
- **Checking only in memory:** concurrent data or other write paths can break conditions. Add transactions and storage constraints when needed.
- **Over-applying DDD:** a simple CRUD application may only need DTOs, clear services, and appropriate data constraints. Only introduce entities, value objects, or domain services when they help express and protect real rules.

Once you have identified entities, value objects, and the scope of each invariant, expose state-changing behaviors through business-named methods, test critical conditions, and protect concurrent data in the right places. This approach keeps the business layer faithful to its purpose: describing what the system must always guarantee, whether requests arrive from an HTTP endpoint, a background job, or another adapter.
