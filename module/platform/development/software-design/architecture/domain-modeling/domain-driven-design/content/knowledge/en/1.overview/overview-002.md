# Business Domain, Domain Model, and Software: The Foundational Relationship

Domain-Driven Design (DDD) starts with a simple insight: software is built to solve a problem in the business world. To design suitable software, the development team must understand that problem, express it in a clear enough model, and let that model guide how the source code is organized.

The three concepts—**business domain**, **domain model**, and **software**—are closely related but not synonymous. The business domain is where the problem exists; the domain model is how people selectively capture and express essential knowledge about the problem; software is the system that implements part of the model to support business operations. Understanding this relationship accurately is the foundation for learning DDD, from strategic design to tactical design.

## Learning Objectives

After this lesson, you will be able to:

- Explain what a business domain is and distinguish it from the scope of an application.
- Describe the role of a domain model in translating domain knowledge into software design.
- Recognize why Ubiquitous Language and model boundaries matter.
- Relate the domain model to subdomain, bounded context, entity, value object, aggregate, repository, and domain event.

## 1. Business Domain: Where the Problem Actually Exists

A **business domain** is the sphere of activity and knowledge that an organization operates in and seeks to address. A domain includes goals, concepts, rules, workflows, roles, events, and decisions that people in that field must make.

For example, in e-commerce, the business is not merely displaying a product list and receiving an HTTP request. It encompasses how customers select items, how the store determines prices, conditions for applying promotions, how inventory is reserved, how payment is confirmed, how goods are shipped, and how returns are handled. Those activities form the business domain that software must support.

A business domain does not necessarily match a single application, department, or system. A retail organization's domain may be divided into subdomains related to sales, inventory management, shipping, customer care, and finance. One application may support multiple parts of the domain; conversely, one part of the business may be supported by multiple applications.

It is important to distinguish **understanding the business** from **knowing UI requirements**. A requirement like “add a Cancel Order button” describes an action in the user interface. Understanding the business requires deeper answers:

- Who has the authority to cancel an order?
- In which states can an order be canceled?
- What happens to the payment and the reserved stock?
- If the order has already been handed over to the carrier, what is the handling process?

Those answers reveal the real rules and constraints of the domain. If the development team only implements the button without understanding these rules, the software may run cleanly from a technical standpoint while still allowing an operation that is invalid from a business standpoint.

## 2. Domain Model: A Selective Expression of the Business

A **domain model** is a purposeful abstraction of the business domain. The model selects the concepts, relationships, states, behaviors, and rules necessary to explain or solve a specific group of problems.

A model is not a complete copy of the real world. It omits details irrelevant to the goal at hand and highlights what influences business decisions. Therefore, two teams may build two different models for the same organization if they are solving two different problems.

Consider order creation in an online store. A simple model might contain:

- **Customer:** the person making the transaction and providing delivery details.
- **Order:** a purchase request with its own lifecycle and state.
- **Order Line:** the product, quantity, and unit price agreed upon at the time of ordering.
- **Money:** a monetary value consisting of an amount and a currency.
- **Rules:** quantity must be valid; an order must have at least one order line before confirmation; a shipped order cannot be canceled via the pre-shipment cancellation flow.

These elements help the development team reason about the business using meaningful concepts. They also clarify design questions: does an order line's price change if the catalog price changes, which states allow adding products, and what conditions must order confirmation verify?

| Business information | How to model it | Consequence for software |
| --- | --- | --- |
| The price agreed at order placement must be preserved | Order line stores the unit price at order time | Later product price changes do not alter totals of past orders |
| Quantity must be greater than 0 | Quantity is a value validated against the rule | Cannot add an order line with zero or negative quantity |
| An order has a lifecycle | Order has states and state-transition behaviors | Software controls when confirmation or cancellation is permitted |
| Total amount must sum values of the same currency | Monetary value represents both amount and currency | Calculation can reject adding two incompatible currencies |

A good model enables people who understand the business and people who write software to talk about a problem using consistent concepts. It also helps the team uncover ambiguities: if two people use the same word with different meanings, the model should expose that difference so the team can align.

### A Domain Model Is Not a Database Schema

A database schema describes how data is stored: tables, columns, keys, and relationships. A domain model describes business meaning: which object has which role, which rules must hold true, and which behaviors change state.

The two may relate to each other, but they do not have to look identical. One domain model may be stored across multiple tables; a table may exist purely as a technical detail to support queries. Conversely, not every database column represents a meaningful domain concept.

If design revolves solely around mapping tables to classes with getters and setters, business rules easily scatter into controllers, services, or disconnected validation snippets. In that case, the data structure may be visible, yet the business model becomes hard to discern.

## 3. Software: Implementing the Model to Support the Business

**Software** is an executable system that stores information, orchestrates workflows, enforces rules, and provides interaction capabilities for users or other systems. In the DDD approach, software must reflect the critical concepts and rules of the domain model.

For example, when a user confirms an order, the software may need to check whether the order has line items, verify confirmation conditions, update the state, and raise an event for other parts to continue processing. Method names like **confirm()** or **cancel()** can directly express business actions. This organization helps anyone reading the code understand what the system is doing at the business level.

Software can drift away from the domain model in several ways:

- Rules are duplicated across multiple screens or APIs, causing each place to handle things slightly differently.
- Identifiers in code use generic technical terms that fail to express the meaning domain experts use.
- State is updated arbitrarily without checking transition conditions.
- A change in workflow forces edits across many components lacking clear boundaries.

When that happens, the software may still function, but domain knowledge becomes hard to locate, hard to verify, and hard to change. DDD aims to make the domain model a meaningful part of both design and code so business changes can be expressed and carried out in a controlled way.

## 4. The Relationship Between the Three Concepts Is a Loop

The foundational relationship can be pictured as follows:

```mermaid
flowchart LR
    A["Business domain<br/>Problems, goals, rules"] --> B["Discovery and collaboration<br/>With domain experts"]
    B --> C["Domain model<br/>Concepts, relationships, behavior"]
    C --> D["Software<br/>Code and runtime behavior"]
    D --> E["Operational feedback<br/>Outcomes and new issues"]
    E --> B
```

This is not a one-off linear process. The development team explores the domain, proposes a model, tests the model in design and code, and learns more from real-world feedback. When processes or rules change, the model must also be revisited and the software adjusted accordingly.

This loop requires collaboration between **domain experts** and the **development team**. Domain experts understand the goals, exceptions, and rules that often never appear in requirement documents. The development team helps turn that knowledge into a clear model, detects contradictions, and evaluates technical implications. Neither side can fully replace the other.

### Ubiquitous Language Keeps the Model Intact

DDD encourages building a **ubiquitous language** for a model's scope. Important terms are used consistently across discussions, documentation, design, and source code.

For instance, if the business distinguishes between “order received,” “order confirmed,” and “handed over to shipping,” the development team should not collapse all three into a generic status like **PROCESSED** if that distinction affects rules. Clear naming helps everyone discuss more precisely and helps code convey intent.

Ubiquitous language does not mean every word has only one meaning across the entire company. A term can carry different meanings in different activities. What is needed is defining the scope within which the terms and model have a unified meaning.

## 5. Defining Model Scope: From Strategic Design to Bounded Context

In a large organization, attempting to create a single model for all activities often produces an overly broad model full of conflicting concepts. DDD addresses scoping through the concepts of **strategic design**.

### Domain and Subdomain

The domain is the overall business area in which the organization operates. A **subdomain** is a smaller-scoped part focused on a group of business problems or capabilities.

In e-commerce, it can be split into sales, inventory management, payment, and shipping subdomains. The exact split depends on the organization's actual operations; there is no fixed list that fits every business.

DDD commonly classifies subdomains by role:

- **Core subdomain:** the part creating differentiating capability or competitive advantage where the organization needs deep understanding and design investment.
- **Supporting subdomain:** the part supporting core operations without generating primary competitive advantage on its own.
- **Generic subdomain:** the part where off-the-shelf or common solutions can be used because no custom differentiation is needed.

Classification helps the team decide where to focus design effort. You should not assume a subdomain type based on department names; you need to consider strategy and how the organization actually creates value.

### Bounded Context

A **bounded context** is an explicit boundary within which a specific model and language apply. Inside that boundary, a term, rule, and relationship are understood in the same way.

For example, the concept “product” in the sales scope may focus on display name, selling price, and description. In the inventory scope, the corresponding concept may focus on SKU, storage unit, and available stock quantity. Both models serve the same business but answer different questions. Forcing them to share a single `Product` object can bloat that object with unrelated attributes and rules.

A subdomain describes part of the business problem; a bounded context defines the applicability scope of a model. The two concepts are related but not identical: a subdomain may be implemented across one or more bounded contexts depending on complexity and system organization.

A **context map** describes bounded contexts and how they relate, integrate, or depend on one another. It helps the team identify where data synchronization is needed, where language translation is required, and where one model risks imposing itself on another.

A bounded context does not automatically mean a microservice, a separate database, or a dedicated team. Model boundaries are decisions about semantics and responsibility; physical deployment still requires weighing operational and architectural requirements.

## 6. From Domain Model to Tactical Design

After defining scope and understanding key concepts, DDD provides tactical design patterns to represent the model in software. These patterns are meaningful when they accurately express the business, not because every project must use all of them.

| Concept | Role in the model | Example in a store |
| --- | --- | --- |
| **Entity** | An object with identity and lifecycle; attributes may change while remaining the same object | An order has its own order ID and goes through multiple states |
| **Value Object** | A value defined by its attributes; usually immutable and without separate identity | Money consisting of an amount and currency |
| **Aggregate** | A group of objects with a consistency boundary; the Aggregate Root controls changes to protect rules | Order manages order lines and the order's state |
| **Repository** | Provides a way to retrieve and store Aggregates from the domain perspective | OrderRepository finds or saves an order |
| **Domain Event** | Represents a business event that has happened and matters to other parts of the system | OrderConfirmed records that the order was confirmed |

For instance, `Money` fits a Value Object because two monetary values with the same amount and currency can be treated as equal by value. `Order` fits an Entity because one order must be distinguished from another even when their internal details are identical.

Aggregates help define where business invariants are protected. If `Order` is an Aggregate Root, changes to order lines must pass through `Order` so status and related conditions are checked. A Repository provides the access point for the Aggregate; it should not become the place holding all business rules. A Domain Event enables other parts to react to an event that occurred without knowing all internal details of the source that raised it.

The following Java snippet illustrates how a business behavior can be expressed in the model. This is a simplified example omitting data type definitions and persistence:

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addItem(ProductId productId, int quantity, Money unitPrice) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be changed");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        lines.add(new OrderLine(productId, quantity, unitPrice));
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("An order must contain an item");
        }
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

Notably in this example, `Order` holds the rules governing order modification and confirmation. A reader can locate the business behavior directly inside the object representing the order rather than piecing together scattered checks. In a real system, confirmation rules may also depend on inventory, payment, or other policies; in that case, the model needs to clearly express responsibilities and boundaries between parts.

## 7. Signs That the Model Is Helping

A useful domain model is not judged solely by the number of classes or the complexity of diagrams. Check whether it helps the team explain and evolve the business:

1. **Names are meaningful to business people.** Team members can read concept names and understand what they represent.
2. **Critical rules are explicit.** The team can pinpoint where a condition is checked and why that condition exists.
3. **State and behavior stay consistent.** Important transitions have clear preconditions instead of allowing arbitrary updates.
4. **Model boundaries are recognizable.** The team knows which terms are valid in which scope and how scopes exchange information.
5. **The model can evolve as understanding grows.** When domain experts uncover exceptions or new rules, the team can update the model and identify which software parts need to change.

If a model is too detached from business language, contains many concepts serving no decision, or forces every part of the system to depend on a single structure, it may be increasing complexity rather than reducing it.

## 8. Common Confusions

- **Equating the business domain with an application:** an application is a supporting tool; the business domain is broader and may span multiple systems.
- **Equating the domain model with the data model:** data is part of the model, yet the model also encompasses meaning, behavior, and rules.
- **Assuming every noun must become an Entity:** some concepts fit Value Objects, while others are merely attributes or reference data.
- **Assuming DDD equals microservices:** DDD helps define models and boundaries; microservices are an architectural choice to consider afterward.
- **Trying to model the entire enterprise at once:** a model needs a defined scope and is refined through collaboration, implementation, and feedback.

## 9. How to Start Modeling a Problem

When approaching a new requirement, start with a concrete business scenario instead of immediately creating tables or classes. You can follow this sequence:

1. Identify who faces the problem and what business outcome they want to achieve.
2. Ask an expert to describe a real scenario, including both normal cases and exceptions.
3. Record the terms, roles, events, states, and rules appearing in the scenario.
4. Question words with multiple interpretations; align on language within the scope being modeled.
5. Identify concepts with identity, values identified solely by attributes, and rules that must always hold true.
6. Try expressing one business behavior in the model, then check with experts whether the model reflects reality accurately.
7. Turn the model into software design, observe the results, and adjust as new knowledge emerges.

For instance, with the scenario “customer cancels an order,” do not stop at updating a status field. Ask when cancellation is permitted, who is allowed to perform it, how payments are handled, when reserved stock is released, and what information the shipping system must receive. Those answers define the model's scope and the rules the software must protect.

## Conclusion

The business domain supplies the problem and knowledge to understand; the domain model selects, organizes, and expresses that knowledge; software implements the model to support real-world operations. These three elements continuously influence one another: domain understanding shapes the model, the model guides design, and using the software generates feedback for the team to improve its understanding.

DDD puts this relationship at the heart of the development process. Strategic design defines the scope and relationships between models; tactical design expresses concepts and rules in source code. When a model is built together with domain experts, uses a ubiquitous language, and maintains clear boundaries, software has a far better chance of accurately reflecting how the organization creates value.
