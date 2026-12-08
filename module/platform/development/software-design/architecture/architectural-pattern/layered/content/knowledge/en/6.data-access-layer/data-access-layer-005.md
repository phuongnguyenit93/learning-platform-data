# Distinguishing Business Models from Entities and Persistence Mapping Models

This lesson belongs to the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED`, aimed at helping learners organize software using layered architecture. In the **Data Access Layer** chapter, we distinguish models that describe business concepts from objects designed to store and read data. Understanding these roles clearly helps the data access layer isolate storage technology while keeping business rules free from table structures or ORM frameworks.

## 1. One Word "Entity," Multiple Meanings

In Java documentation and codebases, the word *entity* is often used for two different concepts:

- **Domain entity:** a business object with a stable identity and its own lifecycle. It represents a concept in the domain and can contain data, behaviors, and rules protecting state.
- **JPA entity (persistence entity):** a class annotated with `@Entity` so an ORM can map the object to stored data. This class carries technical requirements and details for loading, saving, managing relationships, and synchronizing state with the database.

Both roles can be fulfilled by the same class, but they are not synonymous. An `Order` in the domain can be a domain entity because it has an order ID and cancellation behavior. An `OrderRow` can be a JPA entity because it maps a row in a table. Some projects also put `@Entity` directly on the `Order` class and use it for both roles.

Therefore, when discussing "business models" and "persistence entities," be explicit about whether you mean an entity in the domain sense or an entity in the JPA sense.

## 2. The Business Model Answers Domain Questions

The business model (domain model) describes the concepts, relationships, behaviors, policies, and invariants of business operations. For example, for orders, the model may include:

- `Order` with an order ID, customer, order lines, and status.
- `OrderLine` representing a product and ordered quantity.
- `Money` representing an amount together with currency.
- `Order.cancel(...)` checking status and cancellation eligibility before transitioning state.

This model is designed to answer questions such as: can the order be cancelled, is the quantity valid, how is the total calculated, and which state transitions are allowed? It does not need to know whether data is stored in PostgreSQL, MySQL, MongoDB, or another system.

Simple domain example:

```java
package com.example.orders.domain;

import java.util.List;

public class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(OrderId id, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("An order needs at least one line");
        }
        this.id = id;
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.PLACED;
    }

    public void cancel() {
        if (status != OrderStatus.PLACED) {
            throw new OrderCannotBeCancelledException(id);
        }
        status = OrderStatus.CANCELLED;
    }

    public OrderId id() { return id; }
    public List<OrderLine> lines() { return lines; }
    public OrderStatus status() { return status; }
}
```

This snippet illustrates part of a domain model; `OrderId`, `OrderLine`, `OrderStatus`, and the exception are assumed to be defined. `Order` enforces business conditions and controls state transitions. There are no JPA annotations, table names, or column types in this example.

## 3. The Persistence Model Answers Database and ORM Questions

The persistence model describes how data is represented so the storage technology can read, write, and query it. With JPA, this model typically consists of `@Entity` classes, `@Embeddable` types, `@OneToMany` and `@ManyToOne` associations, primary keys, foreign keys, and fields used for version management.

The persistence model can be shaped by:

- Table structures, column names, data types, primary keys, and foreign keys.
- Association fetch strategies (`LAZY` or `EAGER`) and how the ORM tracks changes.
- Unique constraints, indexes, queryability, and performance requirements.
- Schema history, legacy data compatibility, and migration processes.
- Technical fields such as version numbers for optimistic locking or audit timestamps.

Example of what a persistence class might look like:

```java
package com.example.orders.infrastructure.persistence;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_order")
public class OrderJpaEntity {
    @Id
    @Column(name = "order_id")
    private String id;

    @Column(name = "order_status", nullable = false)
    private String status;

    @Version
    private long version;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL,
               orphanRemoval = true)
    private List<OrderLineJpaEntity> lines = new ArrayList<>();

    protected OrderJpaEntity() {
        // Constructor required by JPA.
    }

    public String getId() { return id; }
    public String getStatus() { return status; }
    public List<OrderLineJpaEntity> getLines() { return lines; }
}
```

`OrderJpaEntity` focuses on how the ORM maps data: table names, columns, keys, and associations. The `version` field supports detecting concurrent updates. The `lines` association describes how order lines are stored alongside the order in this configuration. Those details are not necessarily concepts the domain needs to know about.

A real JPA entity class also needs constructors or update methods suited to the mapping, field/property access rules, and bidirectional relationship handling. The example above only illustrates the role of the persistence model, not a complete mapping to copy verbatim.

## 4. Comparing the Two Models

| Aspect | Business model | Persistence model / JPA entity |
|---|---|---|
| Goal | Express domain concepts and business rules | Map data to storage technology |
| Primary questions | Which actions are valid? Which state is right? | Which table/column holds the data and how is it loaded? |
| Common elements | Domain entities, value objects, domain services, aggregates | `@Entity`, `@Embeddable`, ORM relationships, keys, version |
| Changes when | Business policies or concepts change | Schema, ORM, queries, or storage requirements change |
| Framework coupling | Can be framework-free | Usually depends on JPA or persistence libraries |
| Primary consumers | Use cases and domain components | Repository adapters and ORM |

This boundary can be implemented with two separate sets of classes, or with a single class serving both roles. The decision depends on business complexity, schema volatility, independent testing needs, and mapping cost.

## 5. Why Do We Need a Mapping Model in the Data Access Layer?

When the two models are separated, a conversion step between them is required. A mapper or data mapper is responsible for converting data from JPA entities to domain objects and vice versa.

```java
package com.example.orders.infrastructure.persistence;

import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.OrderStatus;
import java.util.stream.Collectors;

class OrderMapper {
    Order toDomain(OrderJpaEntity row) {
        var lines = row.getLines().stream()
            .map(this::lineToDomain)
            .collect(Collectors.toList());

        return Order.reconstitute(
            new OrderId(row.getId()),
            lines,
            OrderStatus.valueOf(row.getStatus())
        );
    }

    OrderJpaEntity toPersistence(Order order) {
        OrderJpaEntity row = new OrderJpaEntity();
        row.setId(order.id().value());
        row.setStatus(order.status().name());
        // Map order lines and set owning-side relationship.
        return row;
    }

    private OrderLine lineToDomain(OrderLineJpaEntity row) {
        // Convert product ID, quantity, and stored price into domain types.
        return new OrderLine(
            new ProductId(row.getProductId()),
            row.getQuantity(),
            Money.ofMinorUnits(row.getUnitPriceMinor(), row.getCurrency())
        );
    }
}
```

This is a sketch of a mapper's responsibilities; factory methods such as `Order.reconstitute(...)`, mapping setters, and `OrderLineJpaEntity` constructors are omitted. In a real system, the mapper must handle all fields, relationships, and rules for restoring persisted state.

A mapper should not invent business rules. When reading a saved order, `reconstitute` can restore existing domain state without replaying a new action like placing an order. If legacy data no longer satisfies current invariants, there must be a policy for handling historical data: rejecting, transforming via migration, or restoring under clearly defined compatibility rules.

## 6. Repository Adapters Keep Storage Details in the Right Layer

The application layer typically uses a repository contract to load and persist the models it needs. An adapter in the data access layer implements the contract using JPA and the mapper.

```java
package com.example.orders.infrastructure.persistence;

import com.example.orders.domain.Order;
import com.example.orders.domain.OrderId;
import com.example.orders.domain.OrderRepository;
import org.springframework.stereotype.Repository;
import java.util.Optional;

@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository jpa;
    private final OrderMapper mapper;

    JpaOrderRepositoryAdapter(
            SpringDataOrderRepository jpa,
            OrderMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpa.save(mapper.toPersistence(order));
    }
}
```

`SpringDataOrderRepository` is a Spring Data repository provided or declared in the persistence module. Domain and Application only know the `OrderRepository` contract; they do not need to import `OrderJpaEntity`, `JpaRepository`, or JPA annotations.

```mermaid
flowchart LR
    A[Application Service] -->|Domain OrderRepository| P[Repository Port]
    I[JpaOrderRepositoryAdapter] -. implements .-> P
    I --> M[OrderMapper]
    M <--> E[JPA Entity / Persistence Model]
    E <--> DB[(Database)]
    M <--> D[Domain Model]
```

The diagram shows that the adapter lives in the data access layer. It converts between the domain model and the persistence model while communicating with the ORM and database. The application layer does not need to know how tables are organized.

## 7. Common Mistakes When Mixing the Two Models

### Putting ORM Annotations and Relationships into the Business Model

If domain classes directly depend on `@Entity`, `@OneToMany`, `EntityManager`, or Hibernate proxies, persistence changes can force changes onto the business model. The domain model also becomes harder to unit-test independently. This can still be a reasonable choice for simple applications, provided the resulting coupling is understood.

### Letting Controllers Return JPA Entities Directly

When a controller returns an entity directly, the storage structure becomes the HTTP contract. Renaming a column, adding a relationship, or adjusting fetch settings can break the JSON API. Lazy loading can also trigger unexpected queries or fail once the persistence context closes. Response DTOs define a communication contract independent of the schema and ORM.

### Putting Business Rules Inside Persistence Entity Callbacks or Setters

A callback such as `@PreUpdate` can be suitable for setting technical fields or simple mapping checks. However, policies like preventing cancellation of a shipped order should be expressed in the business model so every call path enforces them, even outside a specific JPA operation.

### Mirroring Every Table Structure One-to-One in the Domain Model

A table may be split or merged for storage, performance, or migration history reasons. Not every table requires a domain entity, and not every domain object requires its own table. Let the business model reflect domain language and rules, and let the persistence model reflect persistence needs.

## 8. Relationships, Data Loading, and Aggregate Boundaries

ORMs allow declaring object associations such as `@OneToMany` and `@ManyToOne`, but schema relationships do not automatically dictate business boundaries. A foreign key only represents a storage link. An aggregate boundary is defined by the invariants that must be protected together.

For example, order lines can belong to the `Order` aggregate and be mutated through the `Order` root. However, a `Customer` referenced by many orders is not necessarily a child object of each order aggregate. In the persistence model, `OrderJpaEntity` might store `customer_id` as a foreign key; the domain model might hold only `CustomerId` rather than loading the entire customer object.

For large associations, consider explicit loading or suitable projection queries. Avoid relying on arbitrary getter traversal that triggers the ORM to load an entire object graph. That can produce N+1 queries, over-fetch data, or cause model conversion to trigger unintended queries.

## 9. When to Share One Class vs. When to Separate

Separating the domain model and persistence model brings clearer boundaries, but also carries costs: extra classes, mappers, mapping tests, and effort to keep both models in sync. Not every application needs two sets of classes.

| Context | Considerations |
|---|---|
| Small CRUD app, simple rules, stable schema | Can share one class for domain and JPA if the coupling is acceptable |
| Complex business invariants and behaviors | Prefer a domain model that expresses behavior clearly; consider separating mapping to protect the domain |
| Schema changing for optimization or legacy integration | Separating the persistence model limits storage impact on the business model |
| Need to swap ORMs or support multiple data sources | Repository contracts and mappers help isolate each adapter |
| Read services needing custom projections for query optimization | Use dedicated read models/DTOs instead of reusing domain aggregates |

A single class can still hold business behavior while being mapped with JPA. Conversely, splitting into two classes does not automatically produce good architecture if mappers are complex, the two models duplicate each other pointlessly, or every change forces updates in two places. Choose a level of separation proportional to change needs and the value of independence.

## 10. Testing Each Boundary

When models are clearly distinguished, tests have focused goals:

- **Domain model unit tests:** verify behaviors and invariants such as order state transitions, money calculations, or line item validation. No Spring or database needed.
- **Mapper tests:** verify persistence data converts accurately to domain types and back, including IDs, enums, money, relationships, and null values per contract.
- **Repository integration tests:** use a test database to verify queries, save/load, cascades, locking, and transactions work with real mappings.
- **API tests:** verify controllers return DTOs matching the contract without exposing persistence entities or depending on table structures.

Mapper tests are especially valuable when schemas or domain models change. They catch missing fields, incompatible enums, or mis-mapped relationships before failures show up in business flows.

## 11. How to Decide Boundaries in a Project

When designing a class or repository, ask yourself:

1. Does this class describe a business concept and behavior, or how data is stored?
2. If a table name, column type, or ORM changes, should this class have to change?
3. If a business policy changes, is the rule expressed in the business model rather than scattered in mappings or callbacks?
4. Can use cases work with repository contracts and domain models without importing JPA entities?
5. Is there a concrete reason to separate the two models, such as complex business logic, an unstable schema, or multiple adapters?
6. Does mapping properly handle identity, state, relationships, and historical data?

Good boundaries give each model one clear reason to change. The business model changes when business language or policies change; the persistence model changes when storage organization, queries, or persistence technologies change. Both kinds of change can happen at the same time, but they should not be forced to always happen together.

## 12. Key Takeaways

The business model expresses domain concepts, behaviors, and invariants; JPA entities and persistence models express how data maps to tables, columns, relationships, and ORM mechanisms. The word "entity" can mean either a domain entity or a JPA entity, so clarify the context. When the two models are separated, repository adapters and mappers translate between them, keeping persistence details inside the data access layer. Separating models has a cost and is not mandatory for every application: simple CRUD systems can share one class, while complex business logic or evolving schemas often benefit from separate boundaries. Choose based on practical needs and test domain rules, mappings, repositories, and API contracts separately.
