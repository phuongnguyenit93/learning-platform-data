# Business Model in Domain-Driven Design

In an MVC application, the Model is often understood as the data and behavior the application needs to serve the UI. When a system has many business rules, many states, and many ways of interacting, placing all data into simple classes and letting Controllers or Services manipulate them directly causes rules to scatter. A small change can require edits across multiple endpoints, making it hard to tell where business correctness is protected.

Domain-Driven Design (DDD) encourages building a business model that expresses the language, concepts, and rules of the domain being solved. A Domain Model does not merely hold data; it also expresses behavior and protects business invariants. In MVC, the Controller receives interactions, Application orchestrates use cases, the Domain Model enforces rules, and Repositories and adapters handle storage.

This lesson clarifies the meaning of Model in MVC, distinguishes the Domain Model from the View Model and persistence model, introduces the core building blocks of DDD, and illustrates how to organize an order model with explicit behavior.

The Java examples use records and syntax from Java 17 and above. Imports, some command/query types, and framework configuration are omitted to focus on the model; in a project, each public top-level type belongs in an appropriate file.

## 1. Objectives

After this lesson, you can:

- Explain the Domain Model and its role in domain-driven design.
- Distinguish MVC Model, Domain Model, View Model, DTO, and ORM Entity.
- Use ubiquitous language and bounded contexts to define model scope.
- Recognize Entity, Value Object, Aggregate, and Aggregate Root.
- Place invariants and business behavior in the right objects.
- Distinguish Application Services from Domain Services.
- Use Repositories and Domain Events without leaking frameworks.
- Connect the Domain Model to the MVC request flow.
- Test business rules independently of HTTP and databases.

## 2. Model in MVC and Domain Model in DDD

The word Model in MVC has a fairly broad scope. It usually refers to the data and state the application uses to build Views or handle interactions. Depending on the framework, Model can also refer to an object holding attributes passed by the Controller to a template.

Domain Model has a more specific meaning: it is the conceptual model of a business domain, including objects, relationships, behaviors, states, and rules. A Domain Model is an important part of the Model in the MVC sense when the application has substantial business logic, though the two terms are not synonymous.

| Concept | Purpose | Example |
|---|---|---|
| MVC Model | Data and state used by the application for processing/display | Model attributes in Spring MVC |
| Domain Model | Represents business concepts and rules | `Order`, `Money`, `OrderLine` |
| View Model | Data structure optimized for a screen | `OrderDetailView` |
| Request DTO / Form | Data contract received from clients | `CreateOrderRequest` |
| ORM Entity | Structure mapped by ORM to persistence | `OrderJpaEntity` |

In Spring MVC, the `org.springframework.ui.Model` parameter is an attribute container for the View to use. It is not the Domain Model and should not become the place storing rules such as pricing calculation, order confirmation, or status checks.

A small application can use the same class for both Domain Entity and JPA Entity if the model is simple. As business rules grow, separating the Domain Model from persistence and presentation structures allows each model to change for its own reasons.

## 3. Why do we need to model the business domain?

Consider an order creation feature. A simple implementation might be:

~~~java
@PostMapping("/orders")
public String create(CreateOrderForm form) {
    OrderEntity order = new OrderEntity();
    order.setCustomerId(form.getCustomerId());
    order.setQuantity(form.getQuantity());
    order.setStatus("NEW");
    order.setTotal(form.getPrice() * form.getQuantity());

    orderRepository.save(order);
    return "redirect:/orders";
}
~~~

The snippet looks short, yet many business decisions sit inside the Controller:

- Is quantity allowed to be 0 or negative?
- Does the price come from the form or from the product catalog?
- Can an order be created if the product is discontinued?
- Which rounding rule is applied to the total?
- Can the order be confirmed immediately after creation?
- When an order is cancelled, how are inventory and refunds handled?

If the API, admin portal, and background jobs each write similar rules themselves, they can gradually become inconsistent. The Domain Model brings related rules close to the data they protect.

~~~mermaid
flowchart TD
    UI["HTML / REST / Mobile"]
    Controller["MVC Controller"]
    Application["Application Service"]
    Domain["Domain Model<br/>Entity / Value Object / Aggregate"]
    Repository["Repository Port"]
    Adapter["Persistence Adapter"]
    DB[("Database")]

    UI --> Controller
    Controller -->|"Command / Query"| Application
    Application --> Domain
    Application --> Repository
    Repository -. "implemented by" .-> Adapter
    Adapter --> DB
~~~

The Domain Model helps:

- Centralize business rules in meaningful places.
- Protect valid object states.
- Share behavior across multiple UIs and entry points.
- Reduce coupling to HTTP, templates, ORMs, and databases.
- Make business rule testing fast and targeted.

Not every application needs a complex Domain Model. For simple CRUD screens, DTOs and direct persistence operations may suffice. DDD shines when business rules and domain language carry significant complexity.

## 4. Starting from a shared language (Ubiquitous Language)

DDD encourages developers and domain experts to use the same language to describe the system. Class names, method names, events, documentation, and business discussions should reflect agreed concepts.

For example, in a sales system:

- `Customer` is the person placing an order.
- `Order` is an order created from a purchase request.
- `OrderLine` is a line item in an order.
- `Product` is an item being offered.
- `Reservation` is holding inventory stock.
- `Confirmation` is the operation of confirming an order.

Names must reflect how the business domain understands things. If a term such as `Account` means different things to accounting and customer support, do not force both to share a single model without clarifying context.

### 4.1. Modeling verbs, not just nouns

When analyzing the business domain, ask:

- Who performs the action?
- Which object does the action affect?
- Which preconditions must hold before the action?
- What state changes?
- Which event is emitted after the action?
- Which cases must be rejected?

For example, instead of creating an `Order` class full of setters, identify behaviors: `addLine`, `removeLine`, `confirm`, `cancel`, and `markPaid`. These verbs clarify where invariants must be protected.

### 4.2. Rules must have explicit language

A vague rule like "valid order" needs to become concrete conditions:

- An order must have at least one line item.
- Each line has a positive quantity.
- Each product must be available for sale.
- Only orders in `DRAFT` status can be confirmed.
- Total amount must be calculated from price and quantity using currency rules.

When a rule is unclear, discuss it with domain experts rather than guessing and encoding technical conditions.

## 5. Bounded Context and model boundaries

In a large organization, the same concept can carry different meanings across domains. A Bounded Context defines the boundary within which a model and language have consistent meaning.

For example, an e-commerce system might have:

- Sales: manages carts, orders, and selling prices.
- Inventory: manages stock and reservations.
- Payment: manages transactions, refunds, and payment methods.
- Shipping: manages parcels and deliveries.

Sales may need `Product` with a display name and selling price; Inventory needs SKU and available quantity; Shipping needs dimensions, weight, and delivery address. You do not have to use one shared `Product` class across every context.

~~~mermaid
flowchart LR
    Sales["Sales Context<br/>Order / ProductOffer"]
    Inventory["Inventory Context<br/>StockItem / Reservation"]
    Payment["Payment Context<br/>Payment / Refund"]
    Shipping["Shipping Context<br/>Shipment / Address"]

    Sales -->|"Reserve request"| Inventory
    Sales -->|"Payment request"| Payment
    Sales -->|"Fulfillment request"| Shipping
~~~

Each context owns its own model and rules. They communicate via APIs, messages, or integration contracts. A context can use an Anti-Corruption Layer to translate external models into its internal language, preventing concepts from other systems from distorting its own Domain Model.

Do not split bounded contexts mechanically by package or team. Boundaries must emerge from language, rules, and data/business ownership.

## 6. Core building blocks of a Domain Model

Tactical DDD provides several commonly used building blocks:

| Building block | Characteristics | Question to answer |
|---|---|---|
| Entity | Has identity and lifecycle | Who/which is this object over time? |
| Value Object | Defined by value, usually immutable | What meaning and constraints does this value carry? |
| Aggregate | Group of objects protected by a consistency boundary | Which invariants must hold together? |
| Aggregate Root | Single entry point to manipulate the aggregate from outside | Who controls internal changes? |
| Domain Service | Business rule not naturally belonging to a single Entity/Value Object | Which concepts must this behavior coordinate? |
| Domain Event | A domain-meaningful occurrence that has happened | What happened in the domain? |
| Repository | Contract to retrieve and store aggregates | How are business objects loaded/saved? |
| Factory | Encapsulates complex object creation | What are the valid creation conditions? |

Not every domain needs every building block. Use a building block when it helps express rules more clearly.

## 7. Entity: an object with identity and lifecycle

An Entity is identified by identity rather than merely by its current attributes. Two objects with identical data can still be two distinct Entities if their identities differ.

For example, two orders with the same customer, same date, and same total are still two separate orders. `OrderId` identifies each order.

~~~java
public final class OrderId {
    private final UUID value;

    public OrderId(UUID value) {
        this.value = Objects.requireNonNull(value);
    }

    public UUID value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof OrderId id && value.equals(id.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

Other simple domain identifiers and codes can be represented using Value Objects:

~~~java
public record CustomerId(String value) {
    public CustomerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }
    }
}

public record ProductCode(String value) {
    public ProductCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Product code is required");
        }
    }
}
~~~

An Entity typically:

- Has a stable identity.
- Has a lifecycle and state.
- Has behavior that changes state according to rules.
- Controls how important attributes change.
- Prevents external callers from arbitrarily putting it into an invalid state.

Do not create an Entity solely because a database table exists. An Entity is a business concept; a table is a storage detail.

## 8. Value Object: modeling values and constraints

A Value Object has no separate identity; two instances are equal when their constituent values are equal. Value Objects are usually immutable, helping prevent unintended mutations.

Example `Money`:

~~~java
public record Money(BigDecimal amount, Currency currency)
        implements Comparable<Money> {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Amount must not be negative"
            );
        }

        amount = amount.setScale(
            currency.getDefaultFractionDigits(),
            RoundingMode.HALF_EVEN
        );
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public static Money zero(Currency currency) {
        return new Money(BigDecimal.ZERO, currency);
    }

    public static Money of(long amount, Currency currency) {
        return new Money(BigDecimal.valueOf(amount), currency);
    }

    @Override
    public int compareTo(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount);
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException(
                "Quantity must not be negative"
            );
        }
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currencies must match"
            );
        }
    }
}
~~~

`Money` protects rules such as non-negative amounts, decimal precision, and forbidding adding two different currencies. If `BigDecimal` is used directly everywhere, each class may pick inconsistent rounding or comparison rules.

The `zero`, `of`, and `compareTo` methods in the example let subsequent snippets use consistent creation and comparison rules for `Money`. A real system must specify scale and rounding policies per currency or business rule; do not assume every currency has the same number of fractional digits.

Value Objects fit:

- `Money`.
- `Address`.
- `DateRange`.
- `EmailAddress`.
- `ProductCode`.
- `Quantity`.
- `Percentage`.

Do not turn every data type into a Value Object if it has no distinct rules or meaning. The goal is expressing semantics and protecting constraints, not wrapping every `String`.

### 8.1. Comparing Entity and Value Object

| Criterion | Entity | Value Object |
|---|---|---|
| Identity | Has identity | No separate identity |
| Equality | By identity | By value |
| Lifecycle | Mutable over time | Usually immutable |
| Examples | `Order`, `Customer` | `Money`, `Address` |
| Modification | Through controlled behavior | Usually creates a new instance |

## 9. Aggregate and Aggregate Root

An Aggregate is a consistency boundary comprising one or more domain objects. The Aggregate Root is the root object through which external code reads and modifies the aggregate.

Example:

~~~text
Order (Aggregate Root)
├── OrderLine
├── OrderLine
└── OrderLine
~~~

If `OrderLine` only makes sense inside an order, external code should not load and modify it independently. Line-item changes must go through `Order` so totals, quantities, and status update consistently.

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private final List<DomainEvent> domainEvents = new ArrayList<>();
    private OrderStatus status;
    private Money total;

    private Order(OrderId id, CustomerId customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.status = OrderStatus.DRAFT;
        this.total = Money.zero(Currency.getInstance("VND"));
    }

    public static Order create(OrderId id, CustomerId customerId) {
        return new Order(id, customerId);
    }

    public void addLine(
            ProductCode productCode,
            int quantity,
            Money unitPrice) {
        requireDraft();
        Objects.requireNonNull(unitPrice);

        if (!unitPrice.currency().equals(total.currency())) {
            throw new OrderRuleViolation(
                "All order lines must use the order currency"
            );
        }

        if (quantity <= 0) {
            throw new OrderRuleViolation("Quantity must be positive");
        }

        OrderLine line = new OrderLine(
            productCode,
            quantity,
            unitPrice
        );

        lines.add(line);
        recalculateTotal();
    }

    public void removeLine(ProductCode productCode) {
        requireDraft();

        boolean removed = lines.removeIf(
            line -> line.productCode().equals(productCode)
        );

        if (!removed) {
            throw new OrderRuleViolation("Order line does not exist");
        }

        recalculateTotal();
    }

    public void confirm(Instant now) {
        Objects.requireNonNull(now);
        requireDraft();

        if (lines.isEmpty()) {
            throw new OrderRuleViolation(
                "An order must contain at least one line"
            );
        }

        status = OrderStatus.CONFIRMED;
        domainEvents.add(new OrderConfirmed(id, customerId, now));
    }

    public void cancel() {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.CONFIRMED) {
            throw new OrderRuleViolation(
                "Order cannot be cancelled in this state"
            );
        }

        status = OrderStatus.CANCELLED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderRuleViolation(
                "Only a draft order can be changed"
            );
        }
    }

    private void recalculateTotal() {
        Currency currency = total.currency();
        total = lines.stream()
            .map(OrderLine::subtotal)
            .reduce(
                Money.zero(currency),
                Money::add
            );
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }

    public Money total() {
        return total;
    }

    public List<DomainEvent> domainEvents() {
        return List.copyOf(domainEvents);
    }

    public void clearDomainEvents() {
        domainEvents.clear();
    }
}
~~~

The condensed example assumes lines share the same currency and types `Money`, `ProductCode`, `CustomerId`, `OrderLine`, and `OrderRuleViolation` are defined appropriately. Real systems must explicitly define currency, pricing, tax, discount, and rounding policies.

The illustrative constructor selects VND as the order currency. If the domain supports multiple currencies, pass `Currency` into `Order`'s factory/constructor and enforce currency consistency directly inside the aggregate.

Supporting types used in the example can be declared as follows:

~~~java
public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}

public record OrderLine(
        ProductCode productCode,
        int quantity,
        Money unitPrice) {

    public OrderLine {
        Objects.requireNonNull(productCode);
        Objects.requireNonNull(unitPrice);
        if (quantity <= 0) {
            throw new OrderRuleViolation("Quantity must be positive");
        }
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}

public final class OrderRuleViolation extends RuntimeException {
    public OrderRuleViolation(String message) {
        super(message);
    }
}
~~~

### 9.1. Aggregate invariants

An invariant is a condition that must always hold in every valid state of an aggregate. In the `Order` example:

- Every line item has a positive quantity.
- Only orders in `DRAFT` status can add or remove lines.
- An order can only be confirmed when it has at least one line.
- Total amount equals the sum of line subtotals.
- An order can only be cancelled in permitted states.

Invariants should be protected by the Aggregate Root. Do not let external code call setters arbitrarily on important fields.

### 9.2. Aggregates should be small and consistent

Do not lump every related object into one huge aggregate. An oversized aggregate increases loading cost, locking, and concurrent update contention.

Principles:

- Group objects into the same aggregate when they must maintain immediate invariants together.
- Reference other aggregates by ID rather than holding the full object graph.
- Use domain events or application workflows to coordinate changes across aggregates.
- Accept eventual consistency when business rules permit.
- Load data needed for behavior rather than eagerly loading every relationship.

For example, `Order` can store `CustomerId` instead of embedding the entire `Customer`. Changing a customer's address does not have to load and re-save every order ever created.

## 10. Domain Service: rules not naturally belonging to one Entity

Some business rules do not fit cleanly inside a single concrete Entity. A Domain Service expresses that behavior without turning it into a generic technical utility.

For instance, a pricing policy can depend on customer, product, and timestamp:

~~~java
public interface PricingPolicy {
    Money calculatePrice(
        CustomerCategory customerCategory,
        Product product,
        Instant effectiveAt
    );
}
~~~

Or a domain service can check credit allocation across multiple objects:

~~~java
public class CreditAllocationService {
    public boolean canAllocate(
            Money creditLimit,
            Money currentExposure,
            Money requestedAmount) {
        Money projected = currentExposure.add(requestedAmount);
        return projected.compareTo(creditLimit) <= 0;
    }
}
~~~

A Domain Service should:

- Have a name expressing a business rule.
- Not hold arbitrary state between calls.
- Work with domain types rather than Servlet Requests or JPA Entities.
- Not become a dumping ground for logic that Entities were poorly designed to hold.

If a behavior only involves one `Order`, prefer putting it on `Order`. Only extract a Domain Service when the rule genuinely spans multiple objects or has no natural host entity.

## 11. Application Service and Domain Service are different

These two service types are frequently confused.

| Application Service | Domain Service |
|---|---|
| Orchestrates a use case | Executes a business rule |
| Defines transactions and coordinates ports | Does not control protocols or infrastructure transactions |
| Loads aggregates, invokes behavior, saves results | Operates on domain concepts |
| May call email, repository, message ports | Does not send HTTP or touch Servlets directly |
| Example: `PlaceOrderService` | Example: `PricingPolicy` |

An Application Service should normally not contain lots of calculations or state rules. It orchestrates: fetches the actor, loads required data, invokes the Domain Model, saves changes, and emits appropriate results.

A Domain Service should not know whether a request came from an HTML form or a REST API. The same rule can be invoked from multiple use cases.

## 12. Domain Event: describing what has occurred

A Domain Event represents something meaningful that occurred in the domain and is usually named in the past tense:

- `OrderPlaced`.
- `OrderConfirmed`.
- `PaymentCaptured`.
- `StockReserved`.
- `CustomerAddressChanged`.

A Domain Event differs from a command:

- A command requests an action: `ConfirmOrder`.
- An event describes what happened: `OrderConfirmed`.

Example:

~~~java
public interface DomainEvent {
    Instant occurredAt();
}

public record OrderConfirmed(
    OrderId orderId,
    CustomerId customerId,
    Instant occurredAt
) implements DomainEvent {}
~~~

An Aggregate can record events after a behavior succeeds. Application or infrastructure collects and publishes events using an appropriate mechanism.

~~~java
private final List<DomainEvent> domainEvents = new ArrayList<>();

public void confirm(Instant now) {
    Objects.requireNonNull(now);
    requireDraft();
    if (lines.isEmpty()) {
        throw new OrderRuleViolation("Order cannot be empty");
    }

    status = OrderStatus.CONFIRMED;
    domainEvents.add(new OrderConfirmed(id, customerId, now));
}

public List<DomainEvent> domainEvents() {
    return List.copyOf(domainEvents);
}

public void clearDomainEvents() {
    domainEvents.clear();
}
~~~

This supplements `Order` in the Aggregate example. Define when events are cleared and ensure events are only published after data changes have committed.

### 12.1. Publishing events after commit

If messages are sent to a broker before the database transaction commits, consumers may receive an event about a change that later rolls back. A common solution is a transactional outbox: write business data and an outbox record in the same transaction; a separate publisher reads the outbox and dispatches messages.

Not every domain event needs to go to a message broker. An internal event may only coordinate within the same process. Choose the mechanism based on durability and integration requirements.

### 12.2. Events are not logs

A Domain Event is data with business semantics that can trigger subsequent behavior. A log is an observability signal for operations. An event may be logged, audited, or published, yet these three serve different purposes and retention policies.

## 13. Repository and how aggregates are stored

A Repository provides a contract to load and save aggregates. The interface should reflect domain or application needs, rather than exposing ORM APIs.

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Application uses this contract:

~~~java
public class ConfirmOrderService {
    private final OrderRepository orders;
    private final Clock clock;

    public ConfirmOrderService(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    public void handle(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.confirm(clock.instant());
        orders.save(order);
    }
}
~~~

The implementation can use Spring Data JPA, JDBC, or another data source. When the Domain Model is separated from the ORM Entity, an adapter maps between the two models.

There is no need to create a Repository for every table or every Value Object. Usually one Repository manages an Aggregate Root; child objects are persisted through the root to protect consistency.

## 14. Domain Model in the MVC request flow

An order-creation flow can be organized as follows:

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as MVC Controller
    participant App as Application Service
    participant Domain as Order Aggregate
    participant Repo as Order Repository

    User->>Browser: Submit form
    Browser->>Controller: POST /orders
    Controller->>Controller: Bind and validate request DTO
    Controller->>App: PlaceOrderCommand
    App->>Repo: Load required data
    Repo-->>App: Domain objects
    App->>Domain: Invoke business behavior
    Domain-->>App: Valid state or domain error
    App->>Repo: Save aggregate
    App-->>Controller: OrderId / Result
    Controller-->>Browser: Redirect or response
~~~

Each layer has a clear duty:

- Controller handles HTTP, binding, status codes, and View navigation.
- Request DTO represents client-submitted data.
- Application Service orchestrates the use case.
- Domain Model protects invariants and rules.
- Repository loads and persists aggregates.
- View Model / Response DTO prepares data suited for the UI.

The Controller should not compute totals itself or assign business statuses itself. Application should not pass Spring MVC's `Model` or `HttpServletResponse` into the Domain.

## 15. Separating Request DTO, Domain Model, and View Model

Do not default to using the same object for request, domain, and response. Each model has a distinct goal.

~~~java
public record CreateOrderRequest(
    UUID customerId,
    List<CreateOrderLineRequest> lines
) {}

public record CreateOrderLineRequest(
    String productCode,
    int quantity
) {}

public record PlaceOrderCommand(
    CustomerId customerId,
    List<PlaceOrderLine> lines
) {}

public record OrderDetailView(
    String orderNumber,
    String customerName,
    String statusLabel,
    String formattedTotal,
    List<OrderLineView> lines
) {}
~~~

Mapping flow:

1. Request DTO receives and validates data structure from HTTP.
2. Controller or mapper converts DTO into a command with domain types.
3. Application Service invokes the Domain Model.
4. Query service or presenter converts results into a View Model.
5. Controller puts the View Model into a template or serializes the response.

Request DTOs can use `String`, `UUID`, and protocol-convenient types. Domain Models should use expressive domain types such as `OrderId`, `ProductCode`, `Money`, and `OrderStatus`.

In the example, `customerId` is placed in the request to illustrate type mapping. For a real order-creation feature, customer identity must normally be obtained from the authenticated actor in the application layer instead of trusting a `customerId` sent by the client.

View Models can contain `formattedTotal` or `statusLabel` because that data serves display. Do not push those formatted strings back into the Domain Model.

## 16. Boundary validation and Domain invariants

Not every check belongs in the same layer.

| Check type | Example | Appropriate location |
|---|---|---|
| Request structure | Required fields, valid JSON types | Binding / DTO validation |
| Input format | Valid email, parseable date | Boundary / Value Object |
| Business rule | Order must have at least one line | Domain Model |
| Access permission | Is the actor allowed to cancel the order? | Application policy / security |
| State transition | Only draft orders can be confirmed | Domain Model |
| Data existence | Does the product exist? | Application via Repository/port |

DTO validation returns clear input errors before invoking a use case. Domain still must protect invariants because it can be invoked from jobs, messages, or tests that bypass HTTP.

Do not duplicate every constraint across all layers. Place checks where enough semantics exist to decide. For instance, quantity being a positive integer can be enforced in a Value Object or Domain behavior; quantity missing in JSON is a request-contract error.

## 17. Anemic Domain Model and Rich Domain Model

An Anemic Domain Model is a model where Entities mainly contain fields and getters/setters, while most rules live in Services.

Example:

~~~java
public class Order {
    private OrderStatus status;
    private BigDecimal total;

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
~~~

The Service must remember conditions itself:

~~~java
if (order.getStatus() == OrderStatus.DRAFT) {
    order.setStatus(OrderStatus.CONFIRMED);
}
~~~

If multiple services do this, one service can forget to check status or update the total incorrectly.

A Rich Domain Model places behavior and invariants close to the object:

~~~java
order.confirm();
~~~

The `confirm` method guards the necessary conditions itself. External code does not need to know how state transitions work.

However, not every application needs a Rich Domain Model. A mostly CRUD system with few rules and no complex state can use a transaction script or simple service-oriented design. Do not create many domain classes solely to make code look like DDD.

## 18. Persistence and mapping the Domain Model

The Domain Model should not be designed solely around table structure. Databases may have join tables, technical columns, join relationships, or specific column types. Those details belong to the persistence model.

Two common approaches exist:

### 18.1. Using the same class for Domain and JPA

Suitable when the model is simple, rules are few, and ORM annotations do not significantly distort the domain.

Advantages:
- Fewer classes and less mapping.
- Fast CRUD development.
- Less conversion code.

Limitations:
- Domain depends on JPA annotations.
- Lazy/eager relationships can affect usage.
- Constructors and setters may be dictated by the ORM.
- Persistence schemas can distort the business model.

### 18.2. Separating Domain Entity and JPA Entity

Suitable when the domain has rich behavior, complex aggregates, or needs ORM independence.

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    private UUID customerId;
    private String status;
    private BigDecimal total;
    private long version;
}
~~~

The adapter uses a mapper to reconstruct the domain object. The mapper must ensure invariants, identity, version, and aggregate relationships are preserved accurately.

Do not separate solely for abstract purity. Weigh mapping overhead, ORM complexity, testing needs, and likelihood of changing storage technology.

## 19. Testing the Domain Model

The Domain Model can be tested without Spring MVC, an HTTP server, or a database.

Example:

~~~java
class OrderTest {

    @Test
    void cannotConfirmAnEmptyOrder() {
        Order order = Order.create(
            new OrderId(UUID.randomUUID()),
            new CustomerId("customer-1")
        );

        assertThrows(
            OrderRuleViolation.class,
            () -> order.confirm(Instant.EPOCH)
        );
    }

    @Test
    void cannotChangeLinesAfterConfirmation() {
        Order order = anOrderWithOneLine();
        order.confirm(Instant.EPOCH);

        assertThrows(
            OrderRuleViolation.class,
            () -> order.addLine(
                new ProductCode("BOOK-02"),
                1,
                Money.of(100, Currency.getInstance("VND"))
            )
        );
    }
}
~~~

Beyond the examples above, test:

- Totals after adding or removing lines.
- Rejecting mixed currencies if forbidden by rules.
- State transitions following only valid edges.
- Cancelling orders in disallowed states.
- Entity equality by identity.
- Value Object equality by value.
- Domain Events only created when behavior succeeds.

### 19.1. Unit tests and integration tests have different goals

- Domain unit tests verify rules and invariants.
- Application tests use fake Repositories to verify use case orchestration.
- Repository integration tests verify mapping and persistence.
- MVC tests verify binding, responses, and navigation.
- End-to-end tests verify components collaborate properly.

You do not need to boot a database for a test that only verifies an empty `Order` cannot be confirmed. Conversely, unit tests do not prove JPA mappers or transactions work properly.

## 20. Common design mistakes

### Confusing MVC Model with Domain Model

`org.springframework.ui.Model` is only an attribute container for the View. Putting business rules into it blurs responsibility boundaries.

### Using Entities as Request DTOs

Clients can submit fields not meant to be modified such as `status`, `ownerId`, or `approvalState`. Use separate DTOs to define input contracts.

### Letting Controllers contain business rules

Multiple Controllers may duplicate or enforce diverging rules. Move significant behavior into the Domain Model and use cases.

### Entities with only getters/setters

If all changes go through setters, invariants are easily violated. Create business-named behavior methods and restrict field mutation.

### Oversized aggregates

An aggregate containing too many objects increases loading cost, locking, and concurrent update contention. Only group objects that must protect immediate invariants together.

### Creating a Domain Service for every operation

One service per CRUD method does not make a model richer. Place behavior on Entities when it belongs there; only use a Domain Service when there is no natural host.

### Domain Model depending on frameworks

Do not let the Domain Model depend on Servlet API, Spring MVC `Model`, or controller request types. Keep frameworks in adapters and infrastructure when independence is needed.

### Using one model across multiple bounded contexts

The same noun can carry different meanings. Separate models by business context instead of creating one overly broad shared class.

### Over-layering

Not every `String` needs a Value Object and not every table needs an aggregate. Create abstractions only when they express real meaning, rules, or boundaries.

## 21. Workflow for building a Domain Model

When starting a feature, follow this sequence:

1. **Understand the business domain.** Talk with domain experts and align on terminology.
2. **Identify bounded contexts.** Clarify model scope and related systems.
3. **Find Entities and Value Objects.** Identify identities, values, and constraints.
4. **Find behaviors and invariants.** Document preconditions and postconditions for each action.
5. **Identify aggregate roots.** Group objects that must protect consistency together.
6. **Place rules in the right spot.** Entity, Value Object, Domain Service, or Application Service.
7. **Define Repositories and events.** Create only the contracts needed by use cases.
8. **Connect MVC.** Map request DTOs to commands; return View Models or response DTOs.
9. **Separate persistence when justified.** Map Domain Model to ORM Entity in adapters.
10. **Test invariants.** Start with Domain unit tests, then test application and integration.

Before finishing, ask yourself:

- Do class and method names use accurate business language?
- Which objects have identity and which are purely values?
- Which invariants must always hold?
- Is there a clear aggregate root controlling changes?
- Do rules live in the Domain or are they scattered in Controllers?
- Is the Application Service orchestrating or holding too much business logic?
- Does the Domain Model have unnecessary dependencies on HTTP, templates, or ORMs?
- Are bounded contexts sharing one model despite differing semantics?
- Can unit tests verify rules without needing a database?

## 22. Conclusion

The Domain Model represents concepts, behaviors, and rules of a business domain. In MVC, it is the business part of the Model in the broad sense; it differs from Spring MVC's `Model` attributes, View Models, Request DTOs, and ORM Entities.

Domain-driven design starts from ubiquitous language and bounded context boundaries, then models Entities, Value Objects, Aggregates, Domain Services, and Domain Events when needed. The Aggregate Root protects invariants; Application Services orchestrate use cases; Repositories provide storage contracts; Controllers merely convert HTTP interactions into application calls. When these boundaries are clear, business rules can be reused across multiple interfaces, tested independently, and evolved without being dictated by View or database structures.
