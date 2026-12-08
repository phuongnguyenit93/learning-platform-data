# Expressing Concepts, State, and Behavior in Business Language

*Chapter: Business Layer*

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, whose objective is **Learning to organize software using layered architecture**. In a layered architecture, the business layer represents the concepts that the organization actually works with, the states those concepts can hold, and the behaviors that change state according to the rules of the business.

A sales system does not merely process records with `order_id`, `status`, and `total` columns. It needs to understand what an order is, when an order is confirmed, why a shipped order cannot be cancelled, and what rules govern total calculation. When this meaning is clearly expressed in the model and source code naming, readers can understand the software in language close to the business rather than having to deduce rules from scattered data update statements.

## 1. What does the business layer express?

The business layer focuses on the question: **what rules must the system follow to carry out the organization's operations properly?** It typically contains:

- **Business concepts:** Order, customer, contract, payment, appointment, credit limit.
- **States:** Draft, confirmed, shipping, shipped, cancelled; pending approval, approved, or rejected.
- **Behaviors:** Add a product to an order, confirm an order, record a payment, renew a contract.
- **Invariants and conditions:** Quantity must be positive, total amount cannot be negative, a shipped order cannot be cancelled, a rejected request cannot be approved.
- **Supporting concepts:** Monetary price, date range, address, discount policy, or allocation rule.

This is a responsibility for business meaning, not a place to put every operation the application needs to perform. Receiving HTTP requests, converting JSON, opening transactions, or running SQL queries are responsibilities belonging to other layers or components. The business layer can be called by multiple use cases and multiple input channels, without needing to know whether a request arrived from a REST API, a background job, or an admin interface.

For example, an API and an order-import job might both request order confirmation. Both must follow the same condition: the order must still be in draft status and have at least one order line. If the condition is placed inside the order model, different call paths still enforce the same rule.

## 2. Using business language to name the model

Names in source code should reflect how business people refer to things and actions. In an ordering system, names such as `Order`, `OrderLine`, `confirm()`, `cancel()`, `ship()`, and `OrderStatus` convey meaning more clearly than technical names like `DataObject`, `updateFlag()`, or `processStep2()`.

A development team can align on a set of terms:

| Business Term | Agreed Meaning |
|---|---|
| Order | A customer's request to purchase a set of products |
| Order line | A product along with its quantity and applied price in an order |
| Confirm | Transition a valid order from draft to confirmed status |
| Ship | Record that an order has left preparation for delivery |
| Cancel | Terminate an order under the conditions permitted by the workflow |

What matters is not whether English or Vietnamese is used, but that the same concept is named consistently and has a clear definition. If the sales department uses "confirm" to mean a customer approving a quote, while the development team uses it for an internal review step, both sides must clarify before naming classes and methods.

Business language also helps identify concepts that look similar but have different meanings. For example, "paid" does not necessarily mean the same as "shipped"; "cancelled" differs from "rejected." Merging them into a single boolean flag like `completed` makes it hard for the code to express the exact cases the workflow needs to handle.

Shared terminology can be recorded in design documents, use case descriptions, API names, and class names. This practice is often called *ubiquitous language* in DDD. Sharing a common language is a useful practice; adopting full Domain-Driven Design is not a prerequisite for building a clear business layer.

## 3. Distinguishing identity-based objects from value-based objects

Two common modeling concepts are entity and value object. They help express the nature of a concept, though not every Java class needs to be mechanically classified into these two types.

### Entity: an object with a lifecycle and identity

An entity is identified by its identity. Two objects can have the exact same data and still be two different entities because they represent two distinct things.

For example, two orders from the same customer may have the same product list and total amount, yet remain two separate orders because they have different order IDs. Throughout its lifecycle, an order's state and data can change while its identity remains the same.

### Value object: an object identified by its values

A value object is identified by its constituent values. For example, two monetary amounts with the same number and currency can be considered equivalent. A delivery address or a date range can also be modeled as a value object if that is how the business domain uses them.

Value objects should usually be immutable: after creation, their values do not change. When a new value is needed, a new object is created. This reduces implicit mutations and gives comparison a clear meaning.

| Characteristic | Entity | Value object |
|---|---|---|
| Identification | Stable identity | Constituent values |
| Lifecycle | Can change state over time | Typically immutable |
| Comparison | Primarily by identity | By value |
| Examples | Order, customer, contract | Money, address, date range |

An important note: an entity in the business model is not automatically synonymous with a JPA entity. A business entity is about identity and lifecycle in the domain. JPA's `@Entity` is about how the framework maps a class to a database. A project can use the same class for both purposes, or separate the business model from the persistence entity to reduce ORM coupling. That is an architectural decision with trade-offs, not an absolute rule.

## 4. Placing state and behavior together

A model that expresses the business well usually keeps related data together with the valid behaviors for that data. If an order has states and transition rules, the `Order` class is the natural place to express behaviors like confirming, shipping, or cancelling an order.

For example, an order has a simple lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm when it has order lines
    CONFIRMED --> SHIPPED: ship
    DRAFT --> CANCELLED: cancel
    CONFIRMED --> CANCELLED: cancel before shipping
    SHIPPED --> [*]
    CANCELLED --> [*]
```

The rules in this example are: only a draft order can have lines added; only a draft order with at least one line can be confirmed; only a confirmed order can be shipped; a shipped order cannot be cancelled. State should not be modified arbitrarily from outside, because doing so could bypass these conditions.

An illustrative Java model:

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}
```

```java
public record OrderLine(
        String productCode,
        int quantity,
        BigDecimal unitPrice) {

    public OrderLine {
        if (productCode == null || productCode.isBlank()) {
            throw new IllegalArgumentException(
                    "Product code must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be greater than 0");
        }
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "Unit price must not be negative");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

`OrderLine` is a small value object: it holds the product code, quantity, and unit price applied to the line. Its constructor validates conditions so an order line cannot be created with zero quantity or a negative unit price. The `subtotal()` method expresses how the line subtotal is calculated.

The order model can hold state and behaviors:

```java
public class Order {
    private final UUID id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    public void addLine(OrderLine line) {
        ensureDraft();
        lines.add(Objects.requireNonNull(line, "line"));
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                    "Order must have at least one order line");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void ship() {
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                    "Only confirmed orders can be shipped");
        }
        status = OrderStatus.SHIPPED;
    }

    public void cancel() {
        if (status == OrderStatus.SHIPPED
                || status == OrderStatus.CANCELLED) {
            throw new IllegalStateException(
                    "Cannot cancel order in current status");
        }
        status = OrderStatus.CANCELLED;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft orders can modify order lines");
        }
    }

    public UUID id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }
}
```

The snippet uses `UUID` as an illustrative identifier and `BigDecimal` for monetary calculations to avoid the binary precision errors common with `double`. In real financial applications, currency type, rounding rules, and precision should also be modeled; storing only a `BigDecimal` does not fully capture all currency rules.

The key point in the example is that callers cannot directly set `status` to `SHIPPED`. They must call `ship()`, and that behavior checks the precondition itself. As a result, the order's invariants are protected at the very place where the model manages its state. The example uses `IllegalStateException` to keep the code concise; larger systems may define dedicated business exceptions like `OrderCannotBeShippedException` so the application or presentation layer can map them according to the appropriate contract.

## 5. Invariants protect the meaning of concepts

An invariant is a condition that must always hold true for an object or within a business boundary. For example:

- An order line must have a quantity greater than zero.
- A confirmed order must have at least one order line.
- A shipped order cannot return to draft status.
- A payment cannot have a negative amount.
- Remaining credit limit cannot be negative after credit is granted.

If these conditions are checked only in a controller, another call path such as a message handler, batch job, or internal task could bypass them. Putting invariants inside the business model ensures every entry point must obey the same rules.

Input validation should be distinguished from business invariants:

| Check | Example | Usually Appropriate Location |
|---|---|---|
| Structure/protocol | JSON has a `quantity` field, valid date format | Presentation layer or DTO |
| Concept rule | Quantity must be positive, only draft orders can add lines | Business model |
| Use case coordination rule | Current user has permission to act on this order | Application layer and authorization mechanism |
| Storage constraint | Order code has a unique constraint | Database and data access adapter |

A check can appear in multiple layers for different purposes. For example, a controller can reject a negative quantity to give early, clear feedback to the client, while `OrderLine` must still enforce the positive-quantity condition so the model remains valid regardless of where it is constructed.

The business layer should not depend on request DTOs or web framework validation annotations just to enforce core rules. Data may be created from many sources, whereas rules must live alongside the concepts they protect.

## 6. Distinguishing model behavior from application orchestration

A common question is: should logic live in an entity, a domain service, or an application service?

These principles can guide the decision:

- If a behavior mutates state or protects rules of a single concept, consider placing it in the corresponding entity or value object. For example: `order.confirm()`.
- If a business rule does not naturally belong to a single object, a domain service can express that calculation or decision. For example: a policy for allocating an order across multiple warehouses.
- If the job is orchestrating the steps of a use case, an application service is usually appropriate. For example: loading the order, checking permissions, invoking the confirm behavior, saving the result, and publishing an event.

An application service can orchestrate without containing all the rules itself. A simple example:

```java
public class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void execute(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        order.confirm();

        orders.save(order);
    }
}
```

In this example, the service finds the order and orchestrates confirmation, while `Order.confirm()` checks the status and line count. `OrderRepository` is the access contract used by the application layer; its implementation may be backed by JPA, JDBC, or another storage mechanism.

Depending on system scale, the boundary between application service and business service can be organized differently. A simple application does not need a separate service class for every method. What must be avoided is letting important rules scatter into state-update statements across controllers, jobs, and repositories with no single place responsible for protecting them.

## 7. Keeping the business model independent of technical details

The business layer needs to focus on the meaning of concepts. Therefore, the model should minimize direct dependencies on:

- HTTP request/response types or web frameworks.
- SQL queries, table names, and database details.
- Specific ORM or messaging library APIs, unless the project intentionally accepts that coupling.
- Environment variables, deployment configuration, and connection details.
- Display rules such as UI date-time formatting or currency string formatting.

For example, `Order.confirm()` should express the action of confirming an order. It does not need to know how to return HTTP 200, which column to update in the `orders` table, or how to write JSON to a message broker. Outer layers are responsible for translating and coordinating those tasks.

A typical flow:

```mermaid
flowchart TD
    A["REST Controller / Message Handler"] --> B["Application Service"]
    B --> C["Order: confirm()"]
    C --> D["Check invariants and mutate state"]
    B --> E["OrderRepository"]
    E --> F["JPA / JDBC Adapter"]
    F --> G[("Database")]
```

The diagram shows logical responsibilities. They can all run inside a single Java process; separating the business layer from the presentation and data access layers does not imply deploying them as separate services. The concrete dependency direction also depends on how the project organizes its interfaces and adapters.

Some systems use JPA entities directly as the business model to reduce mapping and simplify the application. This can make sense when the domain is simple and the team clearly understands the persistence coupling. For complex domains or when multiple storage strategies are needed, separating the business model from the persistence model can insulate rules from data technology changes. Both are choices with trade-offs; there is no single approach suitable for every application.

## 8. Testing business behaviors and states

When behaviors are expressed as clearly named methods, tests can focus on the rules business stakeholders care about. You do not necessarily need to start Spring or a database to verify a state transition.

For example, test cases for `Order`:

| Scenario | Expected Outcome |
|---|---|
| Create a new order | Status is `DRAFT` |
| Add a valid line while in draft | Line is added |
| Add a line when already confirmed | Rejected |
| Confirm an order with no lines | Rejected |
| Confirm an order with lines | Transitions to `CONFIRMED` |
| Ship a confirmed order | Transitions to `SHIPPED` |
| Ship a draft order | Rejected |
| Cancel a shipped order | Rejected |

A unit test can verify behavior:

```java
@Test
void cannotShipDraftOrder() {
    Order order = new Order(UUID.randomUUID());

    assertThrows(
            IllegalStateException.class,
            order::ship
    );
}
```

And test a valid state transition:

```java
@Test
void confirmsOrderWhenItHasAtLeastOneLine() {
    Order order = new Order(UUID.randomUUID());
    order.addLine(new OrderLine(
            "BOOK-01",
            2,
            new BigDecimal("120000")
    ));

    order.confirm();

    assertEquals(OrderStatus.CONFIRMED, order.status());
}
```

These tests verify the model's rules. Integration tests are still needed to verify saving and loading state, ORM mapping, transactions, and database constraints. Testing at these two scopes answers two different questions: does the model obey the rules, and does the system persist and restore the model correctly?

## 9. Avoiding data-only models or over-modeling

A model that only has getters/setters and holds no rules is often called an *anemic domain model*. This style is not automatically wrong: it can fit simple CRUD applications where most behavior is reading and writing data. However, when there are many states and rules, placing every decision inside procedural services can cause rules to scatter.

Conversely, you should not create abstractions merely to make the model look sophisticated. If a concept only has two simple fields and no dedicated behavior, a small class or data type may suffice. A value object, domain service, or aggregate should only appear when it clarifies a concept, protects a rule, or establishes a useful boundary.

Signs to revisit the design:

- The same state condition is duplicated across multiple controllers or services.
- Any component can arbitrarily change state via public setters.
- Class and method names do not match the terminology used by the business.
- The model contains many HTTP, JPA, or SQL types even though those details do not help express rules.
- Multiple intermediary layers merely pass data through without clear responsibilities.

DDD provides techniques such as entity, value object, aggregate, and domain service for modeling complex domains. Each technique can be applied as needed; there is no need to adopt full DDD or force every application into the same structure.

When designing the business layer, start from a real workflow: identify the concepts business users talk about, their valid states, the actions that change state, and the conditions that must always hold. Then choose a representation that is just sufficient so important rules have names, have an owner responsible for them, and can be tested independently.
