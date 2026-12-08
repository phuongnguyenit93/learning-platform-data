# Strategic Design and Tactical Design: Two Complementary Levels

Domain-Driven Design (DDD) helps the development team turn business knowledge into a meaningful software model. To accomplish that, the team needs to answer two different sets of questions:

- **Strategic design:** Which parts of the business problem is the system solving? Where does each part's model and responsibility live? How do the parts need to coordinate with one another?
- **Tactical design:** Inside a defined business scope, what objects represent business rules and lifecycles? Who is allowed to change state? How are data persisted and events emitted?

These two design levels complement each other. Strategic design establishes boundaries and contexts so the model does not become ambiguous. Tactical design turns the model within each context into executable code. When implementing a business flow, lessons learned from code and operations may prompt the team to adjust strategic boundaries.

## 1. Overview of the Two Design Levels

Strategic design looks at the broader business picture. Tactical design dives into the model inside a Bounded Context. Their relationship can be visualized as follows:

```mermaid
flowchart TD
    A["Business problems and goals"] --> B["Strategic Design"]
    B --> B1["Domain and Subdomain"]
    B --> B2["Bounded Context and Ubiquitous Language"]
    B --> B3["Context Map and integration relationships"]
    B1 --> C["Clear model boundaries"]
    B2 --> C
    B3 --> C
    C --> D["Tactical Design within each Context"]
    D --> D1["Entity and Value Object"]
    D --> D2["Aggregate and Repository"]
    D --> D3["Domain Service and Domain Event"]
    D1 --> E["Source code and business behavior"]
    D2 --> E
    D3 --> E
    E --> F["Feedback from experts, testing, and operations"]
    F --> B
    F --> D
```

| Aspect | Strategic Design | Tactical Design |
|---|---|---|
| Scope | The entire business domain and relationships between parts | One specific Bounded Context |
| Primary question | How should the problem and responsibilities be partitioned? | How should rules and state be modeled? |
| Common concepts | Domain, Subdomain, Bounded Context, Ubiquitous Language, Context Map | Entity, Value Object, Aggregate, Repository, Domain Service, Domain Event |
| Outcome | Boundaries, model ownership, how contexts collaborate | Object model, invariants, consistency boundaries, and persistence mechanism |
| Sign of quality | Every model has clear meaning within its own scope | Business rules are protected by the model itself |

These should not be treated as two closed-off phases. Teams typically explore and refine them iteratively. However, business boundaries need to be understood before deciding on objects and relationships in code; otherwise, the tactical model easily ends up mirroring the database schema or organizational chart rather than the business.

## 2. Strategic Design: Defining Problem Boundaries

### 2.1. Domain and Subdomain

A **Domain** is the problem area in which an organization operates and that software needs to support. For instance, with an e-commerce platform, the domain may include sales, payments, inventory management, shipping, and customer care.

A large domain is usually divided into **Subdomains** so the team can understand and handle each part. DDD commonly distinguishes three types:

| Subdomain Type | Meaning | Typical Treatment |
|---|---|---|
| Core Domain | The part creating competitive advantage or differentiating capability for the business | Invest dedicated experts, modeling, and custom development capability |
| Supporting Subdomain | A part needed for the Core Domain to operate that does not create primary differentiation | Build sufficiently to meet business needs |
| Generic Subdomain | A common capability where many organizations share similar needs | Consider buying, using a service, or adopting a standard solution |

For example, a retail business might have a unique product recommendation algorithm. The recommendation capability could be a Core Subdomain; internal shift scheduling could be a Supporting Subdomain; standard identity authentication could be a Generic Subdomain. Classification depends on the business's actual strategy and can change over time.

Classification helps the team decide where to invest modeling effort. You should not assume a technically complex part is automatically the Core Domain: a workflow that is hard to implement does not necessarily create competitive advantage.

### 2.2. Bounded Context: Where a Model Has Consistent Meaning

A **Bounded Context** is a boundary within which a model and business language have consistent meaning. A term may carry different meanings across different contexts.

Consider the `Customer` concept in e-commerce:

- In Sales, Customer may hold information for purchasing, tiering, and order history.
- In Billing, the corresponding object may be `BillToParty` with tax ID, billing address, and payment terms.
- In Support, the customer profile may focus on support tickets, priority level, and communication history.

If all departments are forced to share a single `Customer` class containing every attribute, the model bloats and changes in one department can affect others. Each context should own a model tailored to its responsibilities.

A Bounded Context is a boundary of a model and language. It **does not automatically equate to a microservice**. One context may be implemented as one or multiple software components; splitting services also depends on deployment requirements, load, teams, and operations. Conversely, splitting an application into many microservices without clear model boundaries does not automatically produce good DDD design either.

### 2.3. Ubiquitous Language: Shared Language Within Each Context

**Ubiquitous Language** is the shared language used by both domain experts and the development team within a Bounded Context. Important terms should appear consistently across:

- Conversations and business documentation.
- Class, method, property, and event names in source code.
- Test scenarios and acceptance examples.
- Status names and rules in the UI or APIs where appropriate.

For example, if the business clearly separates `SubmitOrder` (sending an order for processing) and `ConfirmOrder` (confirming the order has been accepted), the source code should preserve that distinction. A method named `process()` does not reveal which business action is occurring.

Ubiquitous Language does not have to be identical across all contexts. The same word can have different meanings, provided the boundaries and translations between models are clearly defined.

### 2.4. Context Map: Describing Relationships Between Contexts

When a business workflow spans multiple Bounded Contexts, the contexts must exchange information. A **Context Map** describes the contexts and dependencies between them. It helps the team know which model supplies information, which model consumes it, and what protective mechanisms are needed during integration.

Common relationships and integration patterns include:

| Relationship or Pattern | How It Works | When Suitable |
|---|---|---|
| Partnership | Two teams depend on each other and coordinate change plans | Two contexts need synchronization to reach a shared goal |
| Shared Kernel | Two contexts share a small part of the model managed jointly by both sides | Close coordination can be maintained and sync cost is acceptable |
| Customer-Supplier | Upstream context supplies capability or data; downstream voices needs to upstream | One context depends on another context's output |
| Conformist | Downstream adopts the upstream model to reduce negotiation cost | No practical ability to change the upstream contract |
| Anti-Corruption Layer (ACL) | A translation layer protecting the internal model from external concepts and structures | Integrating with legacy systems, partners, or ill-fitting models |
| Open Host Service and Published Language | Upstream exposes a stable interface and published exchange language | Many consumers need to integrate through an explicit contract |
| Separate Ways | Two parts do not integrate when integration cost outweighs benefit | Independent data or processes are acceptable |

For example, Ordering Context may emit information about a placed order. Inventory Context needs that information to reserve stock. If the inventory system's model differs from the order model, Inventory can use an ACL to translate external messages into an internal concept like `StockReservationRequest`. Thus, changes in the order structure do not force the inventory model to change along with it.

A Context Map is not just a technical diagram. It also reflects ownership, dependency strength, and how teams coordinate when contracts evolve.

## 3. Tactical Design: Making the Business Model Work in Code

Once a Bounded Context and its language are defined, the team designs components inside the context. The goal is to place data and behavior in the right places while protecting critical business rules.

### 3.1. Entity: An Object with Identity

An **Entity** is an object identified by identity throughout its lifecycle, even as its attributes change.

For example, an order has code `ORD-1001`. Its status may move from Draft to Placed and then Shipped, yet it remains the same order. Therefore, two orders do not become one simply because they share the same customer, creation date, and total amount.

An Entity typically has:

- A stable identifier.
- Mutable state over its lifecycle.
- Behavior controlling valid changes.
- Equality rules based on identity within the model's scope.

Do not turn every database record into an Entity. If a concept is defined solely by its values and has no independent lifecycle, a Value Object may be more appropriate.

### 3.2. Value Object: An Object Defined by Value

A **Value Object** has no separate identity. Two Value Objects are considered equal when their constituent values are equal according to the model's rules.

Examples:

- `Money(amount, currency)`.
- `Address(street, city, postalCode)`.
- `DateRange(start, end)`.
- `Quantity(value, unit)`.

Value Objects should generally be immutable: when a change is needed, create a new value. This reduces shared mutable state that could be altered unintentionally and allows rule validation at creation time.

Java example:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency must match");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

The snippet demonstrates two traits: `Money` needs no separate identity, and addition checks that both amounts share the same currency. Rules such as whether negative amounts are allowed, maximum decimal places, and rounding behavior must be determined by the context's business rules rather than imposing one universal rule across every system.

### 3.3. Aggregate: A Boundary Protecting Consistency

An **Aggregate** is a cluster of objects managed as a single business consistency unit. Each Aggregate has an **Aggregate Root** acting as the gateway for external interaction with the cluster.

The Aggregate Root is responsible for enforcing **invariants**—conditions that must always hold true after every accepted operation. For instance, in Ordering Context:

- A submitted order cannot have lines added.
- An order must have at least one line before being placed.
- The quantity of each line must be greater than 0.
- The total amount must be computed from valid order lines and pricing policies.

External code invokes behavior on `Order` (the Aggregate Root) rather than directly mutating the internal `OrderLine` list. The Root checks state and conditions before accepting any change.

An Aggregate should not contain every business-related object. An overly large boundary forces many operations to lock and update together, hurting scalability. An overly small boundary can split invariants apart and make them hard to enforce. Choose boundaries based on rules that must remain consistent within a single transaction.

Useful guidelines:

- Access the Aggregate through its Root.
- Keep Aggregate invariants inside the Root's behaviors.
- Reference other Aggregates by ID when appropriate instead of loading an entire object graph into one Aggregate.
- Use a consistent transaction per Aggregate; coordinating across multiple Aggregates typically requires mechanisms like Domain Events, orchestration workflows, or eventual consistency.
- Keep Aggregates small enough that frequent changes do not cause unnecessary contention.

### 3.4. Repository: Loading and Saving Aggregates

A **Repository** provides a way to work with Aggregates as a collection of domain objects. Business code can request finding or saving an Aggregate without knowing whether data is stored in SQL, a document database, or another mechanism.

Example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The concrete implementation can reside in the infrastructure layer using JPA, JDBC, or another storage technology. The domain or application layer depends only on the required contract; database details should not leak into business rules.

Repositories are usually defined per Aggregate Root, rather than creating a repository for every table or child Entity. Read queries serving UI screens, reports, or complex searches can use dedicated query services or read models instead of forcing every read requirement through an Aggregate Repository.

### 3.5. Domain Event: Recording a Business Occurrence

A **Domain Event** represents something meaningful to the business that has already happened. Event names typically use the past tense, such as:

- `OrderPlaced`.
- `PaymentAuthorized`.
- `StockReserved`.
- `ShipmentDispatched`.

Events allow parts of the model to react to a change without tightly coupling every behavior into the same object. For instance, when an order is placed, Ordering Context can record `OrderPlaced`; a handler within the same context can update an internal process or generate information to publish to other contexts.

Distinguish between:

- **Domain Event:** describes an occurrence within a Bounded Context's model. It may be handled internally.
- **Integration Event:** a published contract for other contexts or external systems to consume. It must be designed stably, versioned, and should not directly depend on internal class structures.

A Domain Event can serve as the source for generating an Integration Event, but the two concepts do not have to be the same data type. When publishing events externally, the system must account for data persistence and message sending failing at different times. The Transactional Outbox pattern is commonly used to write the business change and the outgoing message in the same database transaction, after which a separate process dispatches the message. Consumers should also handle duplicates safely since messages may be delivered more than once.

Domain Events are not the same as Event Sourcing. You can use Domain Events in a system that stores current state in a conventional database. Event Sourcing is a different architectural choice in which a sequence of events is stored as the primary source of truth to reconstruct state.

### 3.6. Domain Service: Behavior Not Naturally Belonging to an Entity or Value Object

Some business rules involve multiple objects yet do not clearly belong to a specific Entity or Value Object. When such behavior genuinely belongs to the domain, it can be expressed as a **Domain Service**.

For example, a shipping fee calculation policy may require weight, delivery address, service tier, and carrier policies. Putting this behavior on `Order` would burden Order with responsibilities outside its lifecycle. A `ShippingFeePolicy` or suitable domain service can express that rule more clearly.

A Domain Service should represent a named, meaningful business behavior. Avoid turning it into a dumping ground for logic stripped out of Entities; behaviors tied to an Entity's lifecycle should remain on that Entity.

## 4. Combining Both Levels Through an Ordering Example

Suppose an e-commerce system needs to process an order from placement through delivery.

### Step 1: Partition the Problem Strategically

The team identifies several Subdomains:

- Ordering: receiving and managing orders.
- Payment: authorizing, capturing, and refunding money.
- Inventory: managing sellable stock and reservations.
- Shipping: scheduling and tracking delivery shipments.

After assessing business strategy, the team can determine which capabilities are Core Domain, Supporting, or Generic. This classification depends on the company's actual competitive advantage.

### Step 2: Define Bounded Contexts and Language

Each area has its own model:

| Context | Central Concepts | Responsibility |
|---|---|---|
| Ordering | Order, OrderLine, CustomerOrder | Managing order contents and status |
| Payment | Payment, Authorization, Refund | Managing monetary transactions |
| Inventory | StockItem, Reservation | Managing stock quantities and reservations |
| Shipping | Shipment, Parcel, Delivery | Managing deliveries |

An `Order` in Ordering is not a `Payment` in Payment. Payment may hold an `orderId` to know which order a transaction relates to, without sharing Ordering's entire `Order` Entity. Likewise, Shipping maintains its own `Shipment` lifecycle.

### Step 3: Tactical Design for Ordering Context

In Ordering:

- `Order` is an Entity and Aggregate Root because it has identity, lifecycle, and rules to enforce.
- `OrderLine` can be a Value Object if it has no independent identity and lifecycle in this model.
- `Money` is a Value Object representing monetary amounts and validating operations.
- `OrderRepository` loads and saves the `Order` Aggregate.
- `OrderPlaced` is a Domain Event emitted when the order validly transitions to the placed state.

A sketch of the Aggregate Root's behavior:

```java
public class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;
    private final List<DomainEvent> events = new ArrayList<>();

    public void addLine(OrderLine line) {
        ensureDraft();
        lines.add(Objects.requireNonNull(line));
    }

    public void place(Instant occurredAt) {
        ensureDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        status = OrderStatus.PLACED;
        events.add(new OrderPlaced(id, customerId, occurredAt));
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be changed"
            );
        }
    }
}
```

This snippet illustrates placing rules inside the Aggregate Root. Types such as `OrderId`, `CustomerId`, `OrderLine`, `OrderStatus`, `DomainEvent`, and `OrderPlaced` must be defined according to the actual model. An Application Service can obtain the timestamp from a `Clock`, invoke `place`, persist the Aggregate via the Repository, and coordinate handling events after the persistence transaction commits.

### Step 4: Integrating Between Contexts

After Ordering successfully saves the order, the system can publish the corresponding Integration Event so other contexts continue processing. For example:

```mermaid
sequenceDiagram
    participant Client as Customer
    participant O as Ordering
    participant DB as Ordering DB / Outbox
    participant I as Inventory
    participant P as Payment

    Client->>O: Place order
    O->>O: Verify Order invariants
    O->>DB: Save Order and Outbox message
    DB-->>O: Commit succeeded
    O-->>I: OrderPlaced (integration event)
    O-->>P: OrderPlaced (integration event)
    I->>I: Create stock reservation request
    P->>P: Create payment request
```

The diagram only illustrates the initial flow. In a real system, stock reservation and payment may complete at different times; one step may fail or be retried. In that case, the team needs to model pending states, timeouts, retries, duplicate message handling, and business compensation. You should not assume multiple Bounded Contexts can participate in a single atomic database transaction.

This example shows the two design levels working together: strategic design establishes Ordering, Inventory, and Payment as contexts with separate models; tactical design defines how `Order` enforces rules inside Ordering; Integration Events connect contexts without forcing them to share the same internal model.

## 5. Process for Applying in a Project

A practical workflow can follow these steps and iterate as understanding evolves:

1. **Discover the domain:** collaborate with domain experts to uncover goals, terminology, workflows, exceptions, and pain points.
2. **Identify Subdomains:** break the problem into business capabilities; evaluate Core, Supporting, and Generic according to organizational strategy.
3. **Propose Bounded Contexts:** find where terminology, rules, and models have consistent meaning; record ownership and responsibility boundaries.
4. **Create a Context Map:** identify dependencies, data flow directions, integration contracts, and where an ACL is needed.
5. **Build Ubiquitous Language:** align on naming across discussions, docs, code, and test scenarios for each context.
6. **Model key behaviors:** define Entities, Value Objects, Aggregates, invariants, and business behaviors.
7. **Design persistence and events:** define Repositories for Aggregate Roots, internal Domain Events, and published Integration Events.
8. **Validate with scenarios:** walk through success, failure, cancellation, retry, and edge-case flows with domain experts.
9. **Refine the model:** if rules are hard to express, Aggregates are too large, or inter-context dependencies are too tight, revisit both tactical and strategic designs.

You do not need to finish an enterprise-wide diagram before writing code. You can start with an important business flow, clarify relevant contexts, model deeply enough to validate, and then expand gradually.

## 6. Common Mistakes

**Using one global model for all departments.** Different departments may use the same word while referring to different concepts. Define contexts and translation rules between them instead of forcing everyone onto one shared Entity.

**Equating Bounded Context with microservice.** Model boundaries must be understood first; distributed deployment decisions also require considering operations, load, independence, and communication cost.

**Starting with class diagrams or database tables.** Storage structures do not inherently convey business meaning. Start from behaviors, rules, and domain experts' language.

**Making Aggregates too large.** An Aggregate containing too many concepts causes frequent transaction contention and makes independent changes harder. Group only objects that must be protected together by invariants.

**Scattering business logic across controllers and generic services.** When all rules live outside the model, Entities become passive data bags and state can be mutated into invalid combinations. Keep behavior close to the data and lifecycle it manages.

**Creating a Repository for every class or every table.** Repositories exist to load and save Aggregate Roots. Specialized read queries can use dedicated mechanisms.

**Emitting events for every technical change.** A Domain Event should express a meaningful business occurrence, such as `OrderPlaced`, rather than merely reflecting that a column was updated.

**Treating Domain Events as Integration Events or Event Sourcing.** These are related concepts with different purposes. Clearly determine which events are internal, which serve as external contracts, and which data serves as the primary source of state.

**Treating the Context Map as a static diagram.** Relationships between contexts can shift as strategy, teams, or integrated systems change. Update the map alongside real-world changes.

## 7. Design Evaluation Checklist

Before implementing a business feature, the team can use these questions to check:

**At the strategic level:**

- Are the Domain and Subdomains described in business language?
- Does the team have clear reasoning for classifying Core, Supporting, and Generic?
- Does each Bounded Context have a consistent scope, responsibility, and language?
- Have homonymous terms with different meanings been distinguished?
- Does the Context Map show dependencies and integration styles between contexts?
- Is an ACL needed anywhere to protect an internal model?

**At the tactical level:**

- Which objects require separate identity and lifecycle to become Entities?
- Which concepts are defined solely by value and suited to be Value Objects?
- Which Aggregate Root is responsible for enforcing each invariant?
- Are Aggregate boundaries small enough and aligned with consistent transactions?
- Do Repositories serve Aggregate Roots and hide storage details?
- Do Domain Events express business occurrences that have happened?
- Do Integration Events have stable contracts and handle duplicate delivery safely?

**At the boundary between levels:**

- Does the tactical model use the exact language of its Bounded Context?
- Do contexts communicate through defined contracts instead of depending directly on each other's internal models?
- When a rule changes, does the team know which context and Aggregate own it?
- Can business scenarios be confirmed by experts and converted into tests?

## 8. Conclusion

Strategic design helps the team partition the business domain into scopes with clear responsibilities and language. Tactical design helps each scope express behavior using Entities, Value Objects, Aggregates, Repositories, Domain Services, and Domain Events.

A good model needs both. Clear strategic boundaries keep tactical models focused with minimal cross-dependencies. A tactical model that accurately reflects the business validates strategic boundaries through real behavior. Teams should view them as two mutually supporting perspectives throughout the cycle of discovering, building, and evolving software.
