# Domain-Driven Design: Goals and Core Philosophy

Domain-Driven Design (DDD) is a software development approach that places business domain understanding at the center of system analysis, design, and implementation. Instead of starting from database tables, UI screens, or frameworks, the development team collaborates with domain experts to understand the problem to be solved, build a model clear enough to express that problem, and let the model drive software design.

DDD is particularly useful when the business domain involves many rules, exceptions, specialized terminology, and interconnected changes. The goal of DDD is to create a software model that accurately reflects how the business operates, helps domain experts and developers understand each other, and keeps complexity under control as the system evolves.

## 1. What Is Domain-Driven Design?

A **domain** is the real-world subject area or problem space that software is built to support. For example, in an e-commerce system, the domain may include sales, payments, inventory management, shipping, and customer care.

A **domain model** is a selective representation of the important concepts, relationships, rules, and behaviors of the business domain within software. A model does not need to replicate the entire real world. It focuses on what is meaningful for the problem being solved.

DDD is an ongoing process of discovering and refining that model through collaboration between people who understand the business and people who build the software. The model is expressed in language, design, and source code so that critical business rules can be seen and verified.

DDD is **not** a framework, a Java library, or a fixed deployment architecture. DDD can be applied in monolithic or distributed systems across different databases and technologies. Design patterns such as Entity, Value Object, and Aggregate are tools to support modeling and implementation; using those patterns alone is not enough to constitute DDD.

## 2. Why Do We Need Domain-Driven Design?

In a complex business system, the main difficulty usually does not lie in storing or retrieving data, but in understanding the rules accurately and keeping them consistent as they change.

If the development team only models data, rules can become scattered across controllers, services, SQL queries, and user interfaces. A change such as “an order can only be confirmed when every item has sufficient stock” may have to be updated in multiple places. Over time, different parts of the system may make conflicting decisions for the same situation.

DDD aims to achieve several goals:

- **Understand the business problem accurately:** the development team clarifies goals, terminology, workflows, constraints, and edge cases before deciding how to implement them.
- **Create a shared language:** domain experts and the development team use the same terms with the same meaning within the scope under discussion.
- **Embed rules into the model:** important behaviors and invariants are expressed in objects with appropriate responsibilities rather than scattered throughout the application.
- **Break down complexity:** define boundaries for different parts of the domain so each part can have its own model and pace of change.
- **Support long-term change:** as domain understanding evolves, the team can adjust the model and source code intentionally.

DDD does not automatically make software correct. Model quality depends on whether the team regularly validates assumptions with domain experts and is willing to revise the model when learning something new.

## 3. Core Principles

### 3.1. Put the Business Domain at the Center

Design decisions should stem from the business problem to be solved. Technology remains important, but it is chosen to support the model and the requirements of the domain.

For example, when designing an ordering workflow, the first critical questions are: when is an order created, what conditions allow confirmation, in which states can a customer cancel, and what happens when payment fails? These answers shape the `Order` model and its behaviors. Choosing an ORM or database table structure comes afterward.

### 3.2. The Model Must Reflect Domain Understanding

A domain model is not a blueprint drawn once and left untouched. It is the result of discovery. When a domain expert explains a new case, the development team may uncover a missing concept, an inaccurate rule, or a boundary that needs to change.

A good model helps answer key business questions. It does not merely hold data; it expresses behavior and valid boundaries for objects.

### 3.3. Ubiquitous Language

**Ubiquitous Language** is a language built by the team and used consistently within a model's scope. These terms appear in conversations, documentation, class names, method names, and tests.

Suppose the business clearly distinguishes three actions:

- `PlaceOrder`: the customer submits an order request.
- `ConfirmOrder`: the system confirms the order after required conditions are met.
- `CancelOrder`: the order is canceled under specific conditions.

If the source code only uses generic names such as `process()`, `updateStatus()`, or `handle()`, the business intent becomes hard to recognize. Clear naming helps readers understand behavior and helps the team spot when the understanding in code diverges from the expert's understanding.

Ubiquitous Language is always tied to the scope of a model. A term may carry different meanings in two different business departments; DDD does not require forcing everyone to use a single word across the entire enterprise.

### 3.4. Collaboration and Continuous Refinement

Domain experts hold the context, goals, and real-world rules. The development team translates that knowledge into an executable model and highlights ambiguities, contradictions, or difficulties in application. Both sides need frequent collaboration rather than one-way requirement handoffs.

Techniques such as scenario-based interviews, example analysis, Event Storming, and discussions using the shared language can help the team discover workflows and rules. These are supporting tools; the core value still lies in understanding the domain and validating the model.

## 4. Strategic Design

Strategic design helps the team see the big picture of the domain, identify which parts create competitive advantage, divide model boundaries, and understand relationships between parts. Three key concepts are **subdomain**, **bounded context**, and **context map**.

### 4.1. Subdomain

A large business domain can usually be divided into subdomains, each addressing a specific group of problems. For e-commerce, examples might include sales, payments, inventory management, shipping, and customer management.

DDD typically classifies subdomains by strategic role:

| Subdomain type | Meaning | Example in e-commerce |
| --- | --- | --- |
| **Core subdomain** | A capability that creates key differentiation for the business; usually requires dedicated design and development investment. | A specialized pricing mechanism or product recommendation engine creating competitive advantage. |
| **Supporting subdomain** | Supports core operations without creating primary competitive advantage on its own. | A workflow for managing a specialized internal request type. |
| **Generic subdomain** | A common capability that many businesses need; off-the-shelf solutions can be considered. | User authentication or sending standard notification emails. |

Classification depends on the strategy and context of each business. A capability may be a core subdomain for one company but only a generic subdomain for another.

### 4.2. Bounded Context

A **Bounded Context** is a boundary within which a model and its Ubiquitous Language have consistent meaning. Inside that boundary, the team can clearly define concepts, rules, and responsibilities. Across boundaries, the same word may be understood or represented differently.

For example, the concept `Product` may appear in multiple contexts:

- In **Catalog Context**, `Product` describes the name, images, display details, and product categories.
- In **Inventory Context**, the relevant information is SKU, sellable quantity, and storage location.
- In **Order Context**, an order line needs to store the description and price at the time of ordering so order history does not change when the catalog is updated.

These three models serve three different goals. Trying to use a single `Product` class across all contexts can introduce many unrelated attributes and tightly couple separate parts.

A Bounded Context is a boundary of a model and language. It is often a good basis for organizing modules or services, but it **does not necessarily equate to a microservice**. Deployment decisions also depend on scale, team structure, operations, and distribution needs.

### 4.3. Context Map

When there are multiple Bounded Contexts, a **Context Map** describes how they relate and exchange data or messages with each other. The map helps the team see where dependencies exist, where model translation is needed, and which team owns integration contracts.

Simple example:

```mermaid
flowchart LR
    C[Catalog Context] -->|Product information| O[Order Context]
    O -->|Payment request| P[Payment Context]
    O -->|Shipping details| S[Shipping Context]
    I[Inventory Context] <-->|Check and update stock| O
```

The diagram above only illustrates possible collaboration flows. In a real system, the team must clearly define who owns the data, what the exchange contracts are, how errors are handled, and how changes in one context affect others.

Several common relationships mentioned in Context Mapping:

- **Customer–Supplier:** one team provides a model or service, while another consumes it and can express contract requirements.
- **Conformist:** the downstream context adopts the model provided by the upstream system.
- **Anti-Corruption Layer:** a translation layer that protects the internal model from unsuitable concepts or structures from external systems.
- **Shared Kernel:** two teams share a small part of the model and must coordinate closely when changing it.

No single relationship pattern fits every situation. The team chooses an integration style based on control, dependency level, and each context's need to protect its model.

### 4.4. Distinguishing Subdomain and Bounded Context

These two concepts are related but not identical:

- **Subdomain** describes how the business problem is partitioned in the enterprise's world.
- **Bounded Context** describes the boundary of a software model and Ubiquitous Language.

The team discovers subdomains to understand which capabilities the business needs, then designs Bounded Contexts to model and implement those capabilities. The two types of boundaries often align closely, though a strict one-to-one match is not required.

## 5. Tactical Design

Once the model scope is defined, tactical design provides patterns to express rules and behavior inside a Bounded Context. Common patterns include Entity, Value Object, Aggregate, Repository, Domain Service, and Domain Event.

### 5.1. Entity

An **Entity** is an object identified throughout its lifecycle by a stable identity. Its attributes may change, but its identity remains the same.

For example, an order has its own `OrderId`. When its status transitions from `DRAFT` to `CONFIRMED`, it is still the same order. Two orders with the same customer, products, and total amount are still two different Entities if their identities differ.

When designing an Entity, determine:

- What identity distinguishes the object?
- What changes are allowed during its lifecycle?
- What behaviors and rules are the responsibility of this object?

An Entity is not simply a row in a database table. Identity and business behavior determine its role in the model.

### 5.2. Value Object

A **Value Object** is defined by the values of its attributes and has no separate identity. Two Value Objects with the same values are considered equivalent in the model. They are usually designed to be immutable to prevent unintended changes.

For example, `Money` may consist of an amount and a currency. `100.00 USD` differs from `100.00 VND`; comparing only the amount while ignoring the currency is insufficient. An `Address` can also be a Value Object if the domain cares about the address content rather than an independent identity.

Value Objects can contain behavior. For instance, `Money` can verify that two monetary values share the same currency before adding them. This keeps rules close to the data they protect.

### 5.3. Aggregate and Aggregate Root

An **Aggregate** is a cluster of objects treated as a single consistency unit for changes. Each Aggregate has an **Aggregate Root** serving as the entry point from outside. External objects must not arbitrarily modify the internal state of an Aggregate; changes must go through the Root's behavior.

For example, `Order` can be the Aggregate Root managing `OrderLine` items. When adding a line item, the Root checks that the order is still in an editable state and that the quantity is valid. When confirming, the Root verifies the order is non-empty and transitions state according to the rules.

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be changed");
        }
        lines.add(Objects.requireNonNull(line));
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be confirmed");
        }
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

This snippet illustrates Aggregate Root behavior; types such as `OrderId`, `OrderLine`, `OrderStatus`, and imports are assumed to be defined. In a real design, additional rules around quantity, pricing, inventory, and cancellation rights must be considered according to domain requirements.

Aggregates help define **consistency boundaries**. Invariants that must be guaranteed within a single transaction usually belong in one Aggregate. Avoid grouping too many objects into a single Aggregate merely because they have data relationships; oversized Aggregates easily cause lock contention, tight coupling, and scalability issues. Between Aggregates, systems typically coordinate via identifiers, application services, or domain events.

### 5.4. Repository

A **Repository** provides a way to retrieve and persist Aggregates as if working with a collection of domain objects. It hides storage details such as SQL, ORM, or table structure from the domain model.

Example of a Repository contract:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The implementation may use JPA, JDBC, or another mechanism. The domain model depends only on the contract it needs. Typically, a Repository is designed around an Aggregate Root rather than creating a separate Repository for every child object inside an Aggregate.

### 5.5. Domain Service

Some business rules do not naturally belong to a specific Entity or Value Object. A **Domain Service** expresses such a rule as a service named in the Ubiquitous Language.

For example, calculating shipping cost may depend on the delivery address, package weight, and multi-party policies. Placing this behavior inside an Entity would distort that Entity's responsibilities, so the team can model it as `ShippingCostCalculator` or an equivalent domain service.

A Domain Service contains domain logic and should operate on domain types. It differs from an Application Service: an Application Service orchestrates a use case by calling Repositories and necessary services, whereas a Domain Service expresses a rule of the domain.

### 5.6. Domain Event

A **Domain Event** represents a meaningful business occurrence that has happened in the domain. Event names are usually in the past tense, such as `OrderConfirmed`, `PaymentReceived`, or `ShipmentDispatched`.

When an order is confirmed, `OrderConfirmed` can be emitted so other parts can continue processing: payment is requested, inventory is reserved, or a shipping workflow is initiated. Event consumers do not need direct access to the internal state of the Aggregate that emitted the event.

Domain events help reduce direct coupling between parts of a system, but they also introduce requirements around processing order, idempotency, failures, and consistency. If events are sent via a message broker after a database transaction commits, an appropriate mechanism such as the Transactional Outbox is needed to avoid saving data successfully while failing to publish the event.

### 5.7. Factory

When creating an Entity or Aggregate involves complex conditions, a **Factory** can gather initialization logic into one clearly named place. A Factory ensures an object is created only when input data satisfies all required rules. For simple initialization, a constructor or static factory method is usually sufficient; there is no need to create a Factory for every class.

## 6. Combined Example: Order Confirmation Workflow

Suppose a business needs to process a customer's request to purchase products. A domain-driven approach might unfold as follows:

1. Domain experts and the development team agree that a customer **places an order** when submitting a request, while the order is only **confirmed** after business conditions are satisfied.
2. The team identifies relevant contexts: Catalog provides product information, Inventory manages stock quantities, Order manages the order lifecycle, and Payment handles payment processing.
3. Within Order Context, the team models `Order` as an Aggregate Root, `OrderLine` as part of the order, and `Money` as a Value Object.
4. The `confirm()` behavior checks invariants belonging to Order. Checking or reserving stock is coordinated with Inventory according to the contract between the two contexts.
5. When the order transitions to the confirmed state, Order emits `OrderConfirmed`. Payment can receive that information to begin the payment workflow.

This example shows how DDD combines two perspectives: strategic design defines boundaries and relationships between contexts, while tactical design expresses rules within each context. Concrete decisions must be validated against the business's actual processes, since each company may have different ordering, payment, and inventory policies.

## 7. Process for Applying DDD in a Project

DDD does not require the team to finish the entire model before writing code. It can begin in small iterations:

1. **Define the problem and goals:** clarify whom the system supports, what problem it solves, and what business outcomes are expected.
2. **Collaborate with domain experts:** gather real-world examples, terminology, rules, exceptions, and key decisions.
3. **Build the Ubiquitous Language:** agree on naming, document ambiguous terms, and use them consistently across discussions, documentation, and code.
4. **Analyze subdomains:** identify core capabilities, supporting parts, and generic parts to prioritize investment appropriately.
5. **Define Bounded Contexts:** find boundaries where terminology, rules, and models have consistent meaning; describe relationships using a Context Map.
6. **Design the model inside each context:** choose Entity, Value Object, Aggregate, and other patterns when they genuinely help express real rules.
7. **Validate with scenarios:** use examples, tests, and domain expert feedback to confirm the model handles important cases properly.
8. **Refine with new understanding:** as the business or understanding changes, update the language, model, boundaries, and code accordingly.

The team can use Event Storming to explore events, commands, roles, and policies in a business workflow. After the discovery session, assumptions still need verification and the results must be turned into a model with clear responsibilities; a diagram by itself is not a complete design.

## 8. When Should and Shouldn't You Apply DDD?

DDD is well suited when the business domain has substantial complexity: many interdependent rules, easily misunderstood terminology, numerous exception flows, multiple teams working concurrently, or frequently changing requirements. DDD is especially valuable when software must express unique capabilities that create business advantage.

For simple CRUD applications where data and operations are nearly direct, building multiple Bounded Contexts, Aggregates, and Domain Services can add overhead without commensurate benefit. Useful principles such as clear naming and grouping related rules can still be applied without implementing every DDD pattern.

The degree of adoption should match the complexity of the problem. DDD is a way of thinking to manage business complexity, not a checklist of design patterns to exhaust.

## 9. Common Misconceptions

- **DDD equals microservices:** incorrect. DDD helps identify model boundaries; a Bounded Context may be deployed as a module inside a monolith or as a separate service when justified.
- **An Entity is just a database table mapping class:** incorrect. An Entity is identified by its identity and usually carries behavior, lifecycle, and its own rules.
- **A Value Object is just a DTO:** incorrect. A Value Object is a domain concept defined by its values and can hold behavior and invariants. A DTO primarily serves data transfer across technical boundaries.
- **An Aggregate is the entire graph of related objects:** incorrect. An Aggregate is an intentionally designed consistency boundary; smaller size and clear rules are generally easier to maintain.
- **Ubiquitous Language only needs a glossary:** insufficient. Terms must be used in conversations and source code, and adjusted as the team deepens its understanding of the domain.
- **Applying tactical patterns alone means doing DDD:** incorrect. If the team does not yet understand the domain, has not aligned on language, and has not established model boundaries, the patterns only add technical structure.

## 10. Conclusion

The core philosophy of Domain-Driven Design is letting domain understanding drive the model and software design. The development team collaborates with domain experts to establish a Ubiquitous Language, divide a large domain into parts with clear boundaries, and express rules through a behavioral model.

Strategic design answers **how the business domain and models should be partitioned** through subdomains, Bounded Contexts, and Context Maps. Tactical design answers **how the model inside each context is structured** through Entities, Value Objects, Aggregates, Repositories, Domain Services, and Domain Events. Both perspectives complement each other so the system accurately reflects the business and can evolve as the organization changes.
