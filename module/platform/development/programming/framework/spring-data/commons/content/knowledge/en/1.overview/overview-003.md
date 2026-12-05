# Concept Map: Entity, Aggregate, Repository, Query Method, and Mapping

When starting with Spring Data, you often see a Java class with `@Id`, an interface extending `CrudRepository`, and a method like `findByStatus`. These components appear together in a data-persistence feature, yet they solve different problems. If you treat all of them merely as table operations, it is easy to end up creating a repository for every class, pushing business rules into queries, or assuming that switching data stores only requires swapping dependencies.

Within the scope of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson builds a map connecting five concepts: **entity, aggregate, repository, query method, and mapping**. Commons provides many shared abstractions and infrastructure; store-specific modules implement them according to their own capabilities. Therefore, it is important to distinguish the domain model, the data-access contract, and how that contract is executed.

The running example is an order-placement system: customers create orders, add order lines, view order lists, and confirm orders. Code snippets illustrate individual aspects and do not form a standalone runnable application; a real application also needs an appropriate Spring Data module, connection configuration, and complete mapping.

## 1. The overall map

You can read the five concepts through five key questions:

| Concept | Core Question | Example in the order system |
| --- | --- | --- |
| Entity | Which object needs continuous identity across changes? | An order has `orderId`; an order line can have `lineId` if the business needs to identify it individually. |
| Aggregate | Which objects share a boundary protecting consistency rules? | An order and its order lines. |
| Repository | Through which contract does the application retrieve and persist aggregates or managed domain objects? | `OrderRepository`. |
| Query method | How does the retrieval contract express conditions, results, and pagination? | `findByCustomerIdAndStatus(...)`. |
| Mapping | How are object state, identifiers, and relationships represented in the data store? | `Order.customerId` is stored in column or field `customer_id`. |

```mermaid
flowchart TD
    UC[Use case: confirm order] --> RP[OrderRepository]
    RP --> QM[Query method: find data]
    RP --> CRUD[Save and delete operations]
    QM --> IMPL[Store module implementation]
    CRUD --> IMPL
    IMPL --> MAP[Mapping and type conversion]
    MAP --> STORE[(Data store)]
    RP --> ROOT[Order: aggregate root]
    ROOT --> LINE[OrderLine: member inside aggregate]
    ROOT --> RULE[Business rules and behavior]
```

The diagram shows responsibilities and relationships, not a claim that every command passes through the exact same internal object chain. Mapping participates on both writes and reads; certain counts, scalar queries, or direct updates do not need to materialize the entire aggregate.

Two relationships to remember:

- **Entity and aggregate belong to the domain-model perspective.** An aggregate can contain multiple objects, including entities and value objects.
- **Repository, query method, and mapping belong to operationalizing the model for storage.** Spring Data provides abstractions for this part, but abstractions do not automatically determine the right aggregate boundaries for your business domain.

## 2. Entity: identity that persists through change

### 2.1. Identity is distinct from state

Suppose order `O-105` transitions from `DRAFT` to `CONFIRMED`. It is still the same order, even though its state has changed. We identify it by its identity, not by the full set of property values.

```text
Before: Order(id=O-105, status=DRAFT, total=350000)
After:  Order(id=O-105, status=CONFIRMED, total=350000)

Identity stays the same; state has changed.
```

An entity typically has:

- An identifier distinguishing it from other entities of the same kind.
- State that can change over time.
- Behavior or rules governing valid transitions.

In Spring Data, a repository needs to know the domain type and identifier type, such as `CrudRepository<Order, UUID>`. That describes the CRUD contract, but it is not enough to conclude that `Order` has valid mapping for every data store.

### 2.2. Entity in the domain model vs. persistence entity

The word "entity" has two common usages:

| Context | Meaning |
| --- | --- |
| Domain modeling | An object distinguished primarily by identity and having a business lifecycle. |
| Jakarta Persistence / JPA | A type managed by a persistence provider under JPA rules, typically declared with `@Entity` and corresponding mapping. |

A class annotated with `@Entity` does not automatically have a good domain design. Conversely, a domain entity does not have to use JPA: it can be persisted via MongoDB, JDBC, or another mechanism.

Spring Data Commons does not require every domain type to carry `jakarta.persistence.Entity`. Mapping annotations and requirements depend on the chosen storage module.

### 2.3. Distinguishing entities from value objects

Suppose an order has a shipping address. If two addresses have identical contents and the business treats them as interchangeable, the address fits the role of a value object. If the system manages each address in an address book with its own identifier, the address object in that context may be an entity.

```text
Order                  -> entity, identified by orderId
ShippingAddress        -> may be a value object within the order
OrderLine              -> may be an entity if it needs lineId and its own lifecycle within the order
Money                  -> typically a value object consisting of amount and currency
```

Roles depend on context. Do not add an ID to every object solely because a storage tool might require a technical key. Technical keys and business-meaningful identities should be kept distinct during design.

Another trap is building `equals` and `hashCode` from all mutable properties of an entity. When a property changes, the object can behave unexpectedly inside a `HashSet` or as a `HashMap` key. Handling identity, unassigned IDs, and persistence-provider-managed objects should be chosen to fit the model and technology rather than mechanically copying value-object equality.

## 3. Aggregate: boundary protecting business rules

### 3.1. The aggregate root is the entry point for changes

An order has multiple order lines. Possible rules include:

- Lines may be added or modified only when the order is in `DRAFT` status.
- The quantity on a line must be greater than zero.
- An empty order cannot be confirmed.
- The total amount must match the order lines and applicable pricing rules.

We group the objects that must jointly uphold these rules into an aggregate. `Order` is the **aggregate root**, the object representing the aggregate and exposing permitted state-changing behaviors.

```text
Order aggregate
├── Order: aggregate root, with orderId
├── OrderLine: order lines belonging to the order
└── ShippingAddress: address snapshot captured for the order

Product aggregate
└── Product: catalog product, with productId
```

`OrderLine` can hold `productId` and the unit price locked at order placement time. Holding a reference to the product does not mean the entire `Product` belongs inside the order aggregate.

Example of domain behavior, simplified to focus on the boundary:

```java
// Method body inside the Order class; persistence mapping not shown yet.
public void confirm() {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException("Only draft orders can be confirmed");
    }
    if (lines.isEmpty()) {
        throw new IllegalStateException("Cannot confirm an empty order");
    }
    status = OrderStatus.CONFIRMED;
}
```

If application code could retrieve the `lines` list and freely mutate it after the order was confirmed, the first rule could still be bypassed. Designing the root requires guarding those mutation paths as well—for instance, exposing only business operations and returning an unmodifiable view of collections.

### 3.2. An aggregate does not equal one table or one Java object

An aggregate can be persisted across multiple tables, as a single nested document, or in other structures. Storage boundaries and business boundaries are related, but they are not the same concept.

| Decision | Primary basis |
| --- | --- |
| Which objects belong in the same aggregate? | Rules requiring consistency and how the business allows changes. |
| How many tables or documents hold the data? | Data-store capabilities, mapping, and operational requirements. |
| Load everything eagerly or on demand? | Access patterns, query shapes, and module choices. |
| Can multiple objects be written atomically? | Transactions, configuration, and actual data-store capabilities. |

A foreign-key relationship or relationship annotation does not automatically establish an aggregate boundary. For example, JPA can map an association from an order to a customer, yet editing an order does not mean pulling the entire customer into the same aggregate.

### 3.3. A design boundary is not yet a transactional guarantee

An aggregate is where you intend to protect consistency. To preserve consistency when multiple requests run concurrently, an appropriate storage mechanism is also required.

For instance, two requests might read the same draft order simultaneously and both modify it. Checking `status` in memory will not catch every race condition. The application may need transactions, version checking, or atomic conditional updates, depending on the data store and scenario.

Do not assume that a single `save(order)` call always provides the same atomicity, locking strategy, or flush timing across JPA, JDBC, MongoDB, and other modules. Commons provides shared contracts; concrete guarantees must be understood in the implementing module.

## 4. Repository: contract for retrieving and persisting domain objects

### 4.1. Two complementary perspectives

In domain-driven design, a repository typically represents a collection of aggregate roots that can be retrieved and stored. A useful principle is to provide repositories for roots so that changes pass through the root and preserve business invariants.

In Spring Data, a repository is simultaneously an interface-based programming model. Repository infrastructure generates a proxy and connects that contract to a store-specific implementation. The framework does not verify on its own that the `T` type you chose is a business-sound aggregate root.

```java
import java.util.UUID;
import org.springframework.data.repository.CrudRepository;

public interface OrderRepository extends CrudRepository<Order, UUID> {
}
```

Here:

- `Order` is the domain type managed by the repository.
- `UUID` is the identifier type used by the contract.
- `CrudRepository` provides operations such as `save`, `findById`, `findAll`, `count`, and `deleteById`.
- The data-store module provides the actual execution; adding Spring Data Commons alone does not create a connection to any database.

You do not need to write an implementation class for every CRUD method. However, the framework still needs to know which module owns the repository, how the domain type is mapped, and where to connect.

### 4.2. Common abstractions

| Abstraction | Primary Role | Selection Note |
| --- | --- | --- |
| `Repository<T, ID>` | Marker interface for domain and ID types. | Does not declare full CRUD operations on its own. |
| `CrudRepository<T, ID>` | Synchronous CRUD contract. | Multi-item results are represented with `Iterable`. |
| `ListCrudRepository<T, ID>` | CRUD variant returning `List` on corresponding multi-element operations. | Choose according to your API and version line. |
| `PagingAndSortingRepository<T, ID>` | Pagination and sorting contract. | Do not assume every version or paging interface extends CRUD; check inheritance when composing contracts. |
| `ReactiveCrudRepository<T, ID>` | Reactive CRUD contract. | Requires a supporting module and driver; do not simply change return types on a synchronous repository. |
| Module-specific interfaces | Add operations for a specific technology. | For example `JpaRepository` or `MongoRepository`; added features do not become universal Commons guarantees. |

This is a map of options, not advice to extend every interface. Expose only the operations the application genuinely needs and that fit the chosen module.

### 4.3. `save` has a shared contract, but execution mechanisms differ

Do not treat `save` simply as an `INSERT` or `UPDATE` SQL statement with identical behavior everywhere. How new objects are detected, how IDs are handled, state transitions, and when interaction with the data store occurs depend on the implementation.

The `save` contract returns the saved object. When you need to continue using the result, use the returned value:

```java
Order saved = orderRepository.save(order);
```

The returned value may carry a generated ID, version, or updated state; some models may return a different instance. Do not assume the passed-in reference always holds the complete post-save state.

Specifically inside a JPA transaction with a persistence context, a managed entity may be synchronized via dirty tracking. Do not generalize that mechanism to every Spring Data repository. For each module, verify whether loaded objects remain managed or are simply mapped Java data objects.

### 4.4. Repositories for roots vs. read queries

If business rules allow changing `OrderLine` only through `Order`, creating an `OrderLineRepository` and modifying lines directly can break the designed boundary.

However, a reporting screen might need a list of order lines without loading full orders. You can design dedicated queries or read models for that need. Distinguish permission to **read a slice of data** from permission to **mutate members inside an aggregate**.

## 5. Query method: describing queries in repository contracts

### 5.1. Derived queries bind to model properties

Suppose `Order` has properties `customerId`, `status`, and `createdAt`:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.CrudRepository;

public interface OrderRepository extends CrudRepository<Order, UUID> {

    List<Order> findByCustomerIdAndStatusOrderByCreatedAtDesc(
        UUID customerId,
        OrderStatus status
    );

    Page<Order> findByCustomerId(UUID customerId, Pageable pageable);

    Slice<Order> findByStatus(OrderStatus status, Pageable pageable);
}
```

The first method name expresses:

```text
findBy
  CustomerId       -> condition on customerId property
  AndStatus        -> combined condition on status
  OrderByCreatedAtDesc -> sort createdAt descending
```

Spring Data infrastructure parses the method-name structure; the data-store module converts supported structures into concrete queries. Commons does not generate a single universal SQL statement for every database.

Supported keywords, return types, and operators can vary across modules. A method name that looks valid in Java is not enough to prove the query runs on the data store in use.

### 5.2. Java properties differ from storage column or field names

Suppose:

```text
Java property:   customerId
SQL column:      customer_id
MongoDB field:   customer_id
```

Derived queries are normally still written using model properties:

```java
findByCustomerId(...)
```

Do not switch to names based on `customer_id` just because the schema uses snake case. Infrastructure resolves the property path first; the module's mapping handles the persisted name in the data store.

Conversely, when writing explicitly declared queries, naming rules depend on the query language. JPQL typically works with entities and properties; SQL works with tables and columns; MongoDB query syntax follows its module's rules. Same-named annotations such as `@Query` in different modules do not mean they accept the same query language.

### 5.3. Query methods are not only derived queries

There are multiple ways to fulfill data-retrieval needs:

| Approach | When it usually fits | What to verify |
| --- | --- | --- |
| Derived query | Relatively short conditions that read clearly from the method name. | Properties, keywords, and return types supported by the module. |
| Explicitly declared query | Explicit query control is needed or method names have grown too long. | Module's annotation, language, and parameter-binding rules. |
| Custom repository fragment | Query algorithm, integration, or optimization does not fit a simple declaration. | How fragments are composed and how data access is implemented. |
| Query by Example | Matching based on values in a probe object and matcher. | Whether the module supports the executor and what expressive limits apply. |

`Example`, `ExampleMatcher`, and repository infrastructure may be shared abstractions, but they do not turn every data store into the same query engine. Business logic with many conditional branches or specialized requirements does not necessarily suit Query by Example.

### 5.4. Business rules do not disappear just because a query condition exists

The following method may be useful for reading pending orders:

```java
List<Order> findByStatus(OrderStatus status);
```

However, the fact that an order appears in the `status = DRAFT` result does not guarantee it is still a draft at a later write time. The query method answers the search condition at query time; the root enforces state-transition rules; transaction and concurrency mechanisms handle conflicts appropriately.

These three responsibilities complement one another. Filtering for draft orders in the query and then removing the check inside `confirm()` leaves a loophole for other call paths.

## 6. Pagination, sorting, and result shapes

Spring Data Commons provides familiar types such as `Sort`, `Pageable`, `Page`, and `Slice`. They describe query requests or results; they do not replace entity mapping.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable firstPage = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id"))
);

Page<Order> orders = orderRepository.findByCustomerId(customerId, firstPage);
```

In this example, the sort properties are Java properties of `Order`; sorting support for their data types must align with the data store. Page indexing starts at `0`.

| Result | Accompanying Information | Selection Meaning |
| --- | --- | --- |
| `List<Order>` | List of elements. | Does not carry total-page metadata or a next-page flag. |
| `Slice<Order>` | A slice of data and navigation info such as whether a next slice exists. | Fits when the UI only needs to keep loading more, without total record counts. |
| `Page<Order>` | Page content plus total element count and total page count. | May require an additional count operation; cost depends on the query and module. |

Do not claim that returning `Page` always runs exactly two queries: implementations may infer or optimize counting in some cases. What matters is recognizing that requesting totals can add overhead.

Stable ordering also matters. If multiple orders share the same `createdAt`, sorting only by timestamp may not uniquely order them. You can add a unique tie-breaker property such as `id` if supported by the data store. Even so, inserts or deletes between two page fetches can still shift offset-based page results; stable sorting does not turn multiple queries into a consistent snapshot.

## 7. Mapping: the bridge from model to storage representation

### 7.1. What does mapping answer?

Mapping typically needs to determine:

- Which field is the identifier, which are persisted properties, and which are transient.
- Corresponding table, collection, column, or field names.
- How nested objects and references are represented.
- How Java types convert to storage types and vice versa.
- How objects are instantiated on read, including constructors or supported instantiation mechanisms.
- Special properties such as version and auditing data, when supported and configured in the module.

Spring Data Commons has shared metadata and conversion infrastructure for modules that use it. That does not mean all modules share a single annotation set or mapping strategy. With Spring Data JPA, the JPA provider handles ORM mapping according to JPA mechanisms.

### 7.2. Same conceptual model, different annotations

Part of a JPA mapping might look like:

```java
import java.util.UUID;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
class Order {

    @Id
    private UUID id;

    @Column(name = "customer_id")
    private UUID customerId;

    protected Order() {
    }

    // Remaining properties, behavior, and mapping omitted.
}
```

Part of a MongoDB mapping, in an alternative implementation approach, might look like:

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "orders")
class Order {

    @Id
    private UUID id;

    @Field("customer_id")
    private UUID customerId;

    // Remaining properties, behavior, and configuration omitted.
}
```

These are two separate options, not two classes with the same name placed in the same package. These excerpts illustrate only identifiers and storage names; they do not yet fully describe ID generation, UUID representation, storing order lines, or object instantiation.

Both `@Id` annotations share the same short name but come from different packages. `jakarta.persistence.Id` belongs to JPA; `org.springframework.data.annotation.Id` belongs to Spring Data and is used by modules that support it. Importing the right one is part of correct mapping.

### 7.3. Store differences influence design

| Option | Helpful design perspective | Do not assume |
| --- | --- | --- |
| Spring Data JPA | Entity and relationship mapping based on a JPA provider; has a persistence context. | Every association must load eagerly or every table is a standalone aggregate. |
| Spring Data JDBC | Access model emphasizing aggregates and relational mapping via Spring Data Relational. | It has the same lazy loading and dirty tracking as JPA. |
| Spring Data MongoDB | Document mapping, allowing embedded data or references by design choice. | Every reference auto-loads or multi-document changes are automatically atomic. |
| Appropriate reactive module | Access following reactive contracts and driver capabilities. | Wrapping a synchronous repository in `Mono` produces a non-blocking access path. |

This table helps frame design questions; it does not replace module documentation. Choosing between embedding and referencing, data-loading strategies, and transactions must match actual needs and technology capabilities.

## 8. Where do projections and metadata sit on the map?

### 8.1. Projections reshape the read view

An order-list screen may only need the order ID, status, and creation timestamp. You can describe a narrower read shape:

```java
import java.time.Instant;
import java.util.UUID;

public interface OrderSummary {
    UUID getId();
    OrderStatus getStatus();
    Instant getCreatedAt();
}
```

A corresponding read repository, when the module supports this projection form:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.repository.Repository;

public interface OrderReadRepository extends Repository<Order, UUID> {
    List<OrderSummary> findByCustomerId(UUID customerId);
}
```

Here `Order` remains the domain type bound to the repository; `OrderSummary` is the result shape of the query method. A projection does not become a new entity or aggregate root. Nor is it a guarantee that the query always fetches only those three fields: optimization capability depends on the projection type, query, and module.

When confirming an order, the application normally needs to work with the aggregate's state and behavior or an equivalent controlled write mechanism. Do not treat a display-only projection as if it always contains enough information to enforce all write rules.

### 8.2. Metadata helps infrastructure understand contracts and models

You can picture two groups of metadata:

| Group | Examples | What does infrastructure use it for? |
| --- | --- | --- |
| Repository metadata | Domain type, ID type, method signatures, return types. | Choosing how to handle methods, parameters, and results. |
| Mapping metadata | ID property, storage names, converters, object instantiation strategy. | Converting between objects and data-store representations. |

A `findByCustomerId` method connects both: the repository contract declares the condition and result; the model identifies what `customerId` is; mapping determines where it lives and how it is represented in the data store.

### 8.3. Auditing adds operation-history metadata

Information such as creation time, modification time, or modifying actor can be supported via auditing when the module and required providers are properly configured. Auditing relates to metadata and the persistence lifecycle.

However, `createdAt` is not identity; `lastModifiedAt` does not replace concurrency control; and knowing who modified an object does not ensure the change obeyed aggregate rules. Keep these roles distinct even when they live together in one Java class.

## 9. Tracing a use case end to end

Consider the requirement: "A customer confirms one of their orders." Assume the system uses a synchronous repository and has an appropriate transaction mechanism configured.

```java
import java.util.UUID;

public final class ConfirmOrderService {

    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public Order confirm(UUID orderId, UUID customerId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (!order.belongsTo(customerId)) {
            throw new IllegalStateException("Not allowed to confirm this order");
        }

        order.confirm();
        return orders.save(order);
    }
}
```

This is an illustrative orchestration flow; the `Order` class needs to implement `belongsTo` and `confirm`. The snippet does not configure transactions itself or fully address concurrent update races. In a real application, transaction boundaries and conflict-handling policies must be set up using the chosen module's mechanisms.

Each step can be read through the five concepts:

1. **Repository** receives `orderId` and returns the order or an empty result.
2. **Mapping** reconstructs object state from the data-store representation according to the loading strategy supported by the module.
3. **Entity** is identified by `orderId`; changing status does not make it a different order.
4. **Aggregate root** validates the confirm action and enforces order invariants.
5. **Repository** persists the outcome; mapping and the data-store implementation determine the concrete write mechanism.

In this example, `findById` is an existing CRUD method—there is no need to invent a new derived query name. If you switch to `findByIdAndCustomerId`, that is a choice about expressing query conditions; access control still needs to be enforced consistently across the application flow.

## 10. Misconceptions that skew the map

| Misconception | Consequence | Accurate understanding |
| --- | --- | --- |
| Every table must have a repository. | Risks opening direct mutation paths into aggregate internals. | Identify roots and mutation paths first; organize write repositories around those boundaries. |
| One aggregate must reside in one table. | Forces domain design into schema shape or splits boundaries poorly. | An aggregate is a consistency boundary; mapping determines storage layout. |
| Having `@Entity` completes domain entity design. | Classes become mere getter/setter bags with scattered rules. | Identity, behavior, and invariants still need to be modeled. |
| Derived queries use database column names. | Fails to resolve properties or expresses invalid paths. | Use model properties; let mapping handle storage names. |
| Because Commons supports an abstraction, every store has matching capability. | Chooses APIs or queries that fail on the current module. | Verify support in the module and driver being used. |
| `save` has identical internal behavior across all repositories. | Misplaced reliance on dirty checking, flush timing, or new-object detection. | Understand both the shared contract and technology-specific mechanics. |
| A projection is just a lighter aggregate. | Uses incomplete data to make business mutation decisions. | A projection is a read shape; an aggregate is a rule boundary. |
| Having a version field or annotation automatically grants full concurrency guarantees. | Assumes conflicts are handled on every write path. | Verify actual support, update paths, and conflict-error handling. |

A query method name so long that it becomes hard to read is also a sign to revisit how you express it. You can separate read needs, use explicitly declared queries, or use custom fragments instead of cramming all business logic into one method name.

## 11. Concept-mapping exercise

### Scenario

A system has the following requirements:

- Each order has a unique code and multiple order lines.
- Each line records the product ID, quantity, and selling price at order time.
- A confirmed order cannot have its lines modified.
- Customers need to view their order list filtered by status, 20 orders at a time.
- The list UI only needs order code, status, and creation timestamp.
- One current service stores data in SQL; the team is considering a document store for another service.

Identify the entity, aggregate root, repository, query method, projection, and mapping responsibilities.

### Suggested answer

1. `Order` is an entity because it keeps identity across changes. `OrderLine` should be evaluated from the business perspective: if operations identify individual lines over time, it can be modeled as an entity inside the aggregate.
2. `Order` is the logical aggregate root for editing and confirming orders. Line-modification operations go through the root so the confirmed status cannot be bypassed via another write path.
3. `OrderRepository` is the contract for retrieving and saving orders. Do not automatically assume a separate write repository is needed for each order line.
4. A query method can filter by both `customerId` and `status`, accepting `Pageable`. Use `Slice` if you only need to know whether a next page exists; use `Page` if the product requires total counts.
5. `OrderSummary` is the projection for the list view. Choosing a projection does not replace aggregate design for editing or confirmation flows.
6. Mapping determines IDs, storage names, how order lines are represented, monetary values, and timestamps. When moving from SQL to a document store, review mapping, transactions, queries, and indexes—do not just swap the parent interface.

Capturing the selling price on each order line also reflects a domain decision: historical order totals must not silently change just because `Product`'s current price changes. That decision must be reflected consistently in both the model and persisted data.

## 12. How to read any repository from now on

When encountering a new repository interface, walk through this order:

1. Check the domain type and ID type: what object is being managed, and what is its identity?
2. Identify the aggregate boundary: which object is responsible for enforcing rules when state changes?
3. Read the access contract: which CRUD operations are exposed, and which query methods serve each use case?
4. Read the result shape: entity, collection, `Page`, `Slice`, or projection?
5. Cross-check mapping and module: how is data represented, which features are actually supported, and what are the transaction and concurrency semantics?

The five concepts fit together into a clear mental path: **entity provides identity; aggregate sets the rule boundary; repository supplies the access contract; query method expresses retrieval intent; mapping connects the model to the data store**. Spring Data Commons lets modules share much of that contract and infrastructure, while model correctness and store capabilities must still be established in your application design.
