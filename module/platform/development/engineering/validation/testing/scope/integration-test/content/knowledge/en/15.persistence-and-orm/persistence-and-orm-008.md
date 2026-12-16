# Lazy Loading, Cascade, Orphan Removal, and Session Boundaries

## 1. The Problem: Green Inside a Transaction, Yet the API Still Fails

An ordering application uses Spring Boot, Hibernate/JPA, and PostgreSQL. One test calls the repository, loads `OrderEntity`, accesses `order.getItems()`, and everything works. Yet on the exact same data, when the controller returns JSON to a client, `LazyInitializationException` erupts. Another test removes an item from the Java list, sees the list shrink, yet a subsequent API query still finds the item in the database. A third test deletes an order and accidentally deletes the customer too because `cascade = ALL` was placed on the wrong side of the relationship.

These bugs share a single root cause: **Java object state, JPA persistence context state, Hibernate session/transaction boundaries, and committed database state are all different things**.

This lesson belongs to the **Persistence and ORM** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on designing integration tests verifying real interactions among APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain stable CI suites.

In this lesson, we examine four closely related yet distinct concepts:

- **Lazy loading:** relationships or fields loaded only when accessed while an appropriate persistence context remains active.
- **Cascade:** entity lifecycle operations propagated from a parent entity to related entities per configuration.
- **Orphan removal:** a child entity detached from an owning relationship deleted by the ORM when applicable rules hold.
- **Session boundary:** the window during which entities remain managed and capable of lazy loading; distinct from transaction boundaries and HTTP response boundaries.

### Learning Objectives

After this lesson, you will be able to:

1. Describe transient, managed, detached, removed, flush, clear, commit, and rollback states in JPA.
2. Explain when lazy collections/proxies initialize and when `LazyInitializationException` occurs.
3. Distinguish default fetch modes of `@ManyToOne` and `@OneToMany`, spot N+1 queries, and pick intentional fetch plans.
4. Distinguish `CascadeType.PERSIST`, `MERGE`, `REMOVE`, `ALL`, `orphanRemoval=true`, and database `ON DELETE CASCADE`.
5. Write helper methods keeping both sides of bidirectional associations synchronized.
6. Test create/update/remove using JUnit, Spring Boot data slices, and PostgreSQL Testcontainers with `flush`/`clear`.
7. Design full API → service → transaction → database integration tests with Open Session in View disabled where needed.
8. Manage test fixtures, test independence, concurrent update failures, and CI diagnostics.

## 2. Concept Map: An Object Graph Is Not the Database

Suppose a business aggregate consists of an order and multiple line items:

~~~text
Java object graph                           PostgreSQL
OrderEntity                                  orders
  id = O-123                                   id = O-123
  items = [Item A, Item B]                   order_items
    Item A.order = OrderEntity                 A.order_id = O-123
    Item B.order = OrderEntity                 B.order_id = O-123
~~~

When a test calls:

~~~java
order.getItems().remove(itemA);
~~~

the only thing guaranteed immediately is that **the in-memory collection changed**. Whether the database deletes row `A` depends on mapping, owning side, dirty checking, `orphanRemoval`, managed/detached state, and whether the transaction flushes and commits.

A test asserting:

~~~java
assertThat(order.getItems()).hasSize(1);
~~~

proves only that the in-memory list has one element. It **does not prove**:

- SQL `DELETE FROM order_items ...` executed.
- The row is absent from PostgreSQL after commit.
- The service ran inside a proper transaction when the HTTP request finished.
- Another client can read the committed state.
- Unrelated records were not accidentally deleted by a cascade.

### 2.1. Layers to Observe

| Layer | What Is Observed | Risk of False Pass |
| --- | --- | --- |
| Java object | Lists, fields, references | Sees only in-memory changes |
| JPA persistence context | Managed entities, cached associations | Queries return same identity object instead of reflecting new SQL |
| Hibernate flush | SQL sent inside transaction | Flush does not equal commit |
| Database transaction | Rows visible within transaction | Reads uncommitted data |
| Independent connection/tx | Committed data per isolation | May need to await asynchronous commits |
| HTTP API | Response/JSON returned to clients | Serializer might lazy-load or expose entity graph |
| Messaging consumer | Side effect on another thread/tx | Uncommitted fixtures stay invisible to consumer |

Integration testing aims to choose **real observation points at the exact boundary being guarded**, rather than inferring one layer from assertions at another.

## 3. Entity Lifecycle: Transient, Managed, Detached, and Removed

JPA `EntityManager` manages entities inside a **persistence context**. Hibernate `Session` is Hibernate's ORM implementation API closely tied to the persistence context, yet "session", "transaction", and "database connection" are not interchangeable in every situation.

~~~mermaid
flowchart LR
    A[Transient: new Order] -->|persist| B[Managed]
    B -->|detach / clear / context closed| C[Detached]
    C -->|merge returns managed copy| B
    B -->|remove| D[Removed]
    D -->|flush + commit| E[(Row deleted)]
    B -->|flush SQL then commit| F[(Rows written)]
    F -. object can stay managed .-> B
~~~

Key facts:

- **Transient/new:** entity not tracked by a persistence context; mutating fields does not touch the DB.
- **Managed:** tracked by `EntityManager`; Hibernate dirty-checks mutations to emit SQL on flush.
- **Detached:** no longer attached to a persistence context; field mutations do not auto-flush.
- **Removed:** marked for deletion in the context; SQL fires on flush.
- **`merge(detached)`:** usually **returns a managed copy**; it does not turn the original detached object into a managed one.
- **`flush()`:** synchronizes pending SQL to the database inside the transaction.
- **`commit`:** confirms the transaction; changes become committed per isolation rules.
- **`rollback`:** undoes transactional DB effects, excluding external side effects like HTTP calls, Kafka publishes, or independent transactions.

### 3.1. Verifying Lifecycle Transitions

~~~java
OrderEntity order = new OrderEntity(
        UUID.randomUUID(), "client-" + UUID.randomUUID());

entityManager.persist(order); // managed
entityManager.flush();        // sends INSERT if not yet sent
entityManager.clear();        // detaches all managed entities

OrderEntity reloaded =
        entityManager.find(OrderEntity.class, order.getId());

assertThat(reloaded).isNotSameAs(order);
assertThat(reloaded.getClientOrderId())
        .isEqualTo(order.getClientOrderId());
~~~

This snippet requires matching entity classes and schema. It proves the row can be reloaded through the persistence context after flush/clear, **though if the test remains inside the same transaction**, commit is not yet proven.

### 3.2. Persistence Context Cache Can Mask Queries

JPA enforces an identity map: inside one persistence context, one database identity maps to one managed object. Calling `find()` a second time can return that managed object without issuing a fresh SQL query.

Accordingly, when testing mappings or DB persistence, follow:

~~~text
arrange entity/fixture
  → persist/save
  → flush
  → clear
  → find/query again
  → assert protected fields
~~~

Do not apply `flush`/`clear` mechanically in every test: pure business logic tests rarely need them. For **mappings, cascades, and orphan removal**, however, they eliminate an entire class of false positives.

## 4. Lazy Loading: When Does Hibernate Load an Association?

### 4.1. `LAZY` vs. `EAGER` Mappings

JPA specifies defaults that often surprise developers:

| Relationship | Default JPA Fetch | Consequence |
| --- | --- | --- |
| `@OneToMany` | `LAZY` | Collection usually unloaded with parent entity |
| `@ManyToMany` | `LAZY` | Collection usually deferred |
| `@ManyToOne` | `EAGER` | Easily pulls unneeded data unless configured explicitly |
| `@OneToOne` | `EAGER` | Can bloat queries; LAZY has implementation caveats |
| `@Basic` | `EAGER` | Basic LAZY requires bytecode enhancement/provider support |

**`FetchType.LAZY` is a mapping hint/semantics**, not a promise that "no SQL fires before the getter line". ORMs optimize differently by provider, fetch graph, bytecode enhancement, or query shape. Conversely, `EAGER` does not guarantee a single SQL `JOIN`; Hibernate may issue secondary queries.

For to-one associations in performance-sensitive systems, teams often **explicitly declare `LAZY`** to control loaded graphs:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private OrderEntity order;
~~~

For `@OneToMany`:

~~~java
@OneToMany(mappedBy = "order",
           cascade = CascadeType.ALL,
           orphanRemoval = true,
           fetch = FetchType.LAZY)
private List<OrderItemEntity> items = new ArrayList<>();
~~~

Use `CascadeType.ALL` only when items **genuinely belong to the order's lifecycle**. Never copy that setting onto customers, products, or shared resources referenced by multiple aggregates.

### 4.2. Lazy Proxies/Collections and Initialization Timing

Example:

~~~java
OrderEntity order = entityManager.find(OrderEntity.class, orderId);

// Under standard mappings and providers, collection is not loaded yet.
assertThat(Hibernate.isInitialized(order.getItems())).isFalse();

int count = order.getItems().size(); // May trigger SQL SELECT.

assertThat(Hibernate.isInitialized(order.getItems())).isTrue();
~~~

`Hibernate.isInitialized(...)` is a Hibernate-specific API useful in tests to verify lazy strategies. If earlier code logged, serialized, or traversed the collection, or the query used a fetch graph, the collection may already be initialized and `isFalse` fails.

Touching a getter is **not necessarily** the only SQL trigger; persistence context state, L2 cache, and bytecode enhancement also play roles.

### 4.3. How `LazyInitializationException` Happens

~~~text
Transaction/session A:
  Load OrderEntity O, items uninitialized
  Return O from service
  Commit/close persistence context

HTTP serialization:
  Jackson traverses O.items
  Hibernate collection needs extra SQL load
  Yet entity has no active session attached
  → LazyInitializationException
~~~

A classic case:

~~~java
OrderEntity order = service.findEntity(id); // service tx already ended
return order.getItems().size();            // no active session left
~~~

Not every access on a detached entity fails: already-loaded scalar fields or pre-initialized collections remain readable. **Failure occurs when loading an uninitialized lazy association with no active persistence context.**

### 4.4. Do Not Confuse Session Boundaries with Transaction Boundaries

- A `@Transactional` Spring service typically opens/joins a transaction and maintains a persistence context for the call duration.
- Persistence contexts can outlive transactions in special modes such as OSIV or extended persistence contexts.
- Having an open Hibernate session **does not prove** lazy reads occur inside the business database transaction.
- A detached proxy never "reattaches" to a session merely because a `DataSource` exists somewhere.
- A Kafka listener thread has its own transaction/context; it never inherits an HTTP request's transaction.

In integration tests, verify **actual behavior at the service/API boundary** rather than relying on `@Transactional` on the test method.

## 5. Open Session in View: Convenient, Yet Masks Bugs

**Open Session in View (OSIV)** in Spring MVC/JPA keeps the persistence context open across web request rendering so JSON serialization can trigger lazy loads after the service transaction ended.

Spring Boot Servlet apps often enable OSIV by default via `spring.jpa.open-in-view` (depending on version/config). While OSIV is on, controllers returning raw entities can appear to "work" because the serializer still lazy-loads associations.

However, this causes:

- Extra SQL queries firing during HTTP response rendering outside the service transaction.
- Hidden N+1 queries, unintended graph loading, and slow responses.
- API contracts tightly coupled to entity mappings.
- Immediate failures if OSIV is turned off or a non-web caller invokes the same service.
- Infinite serialization loops on bidirectional associations.

**Never treat OSIV as the default fix for `LazyInitializationException`.** A clean API design **fetches the needed graph inside the service transaction and maps to a DTO**.

### 5.1. Explicitly Testing Boundaries with OSIV Off

In full API integration tests or deliberate application settings:

~~~properties
spring.jpa.open-in-view=false
~~~

Or:

~~~java
@SpringBootTest(properties = "spring.jpa.open-in-view=false")
@AutoConfigureMockMvc
class OrderDetailsApiIT {
    // Test GET /api/orders/{id} against real database.
}
~~~

With OSIV disabled, controllers/serializers attempting lazy loading on detached entities fail fast and visibly. This **tests a specific boundary policy**; if production still leaves OSIV enabled, document that difference rather than claiming identical lifecycle settings.

### 5.2. Mapping to DTOs Inside the Service Transaction

~~~java
public record OrderItemView(String sku, int quantity) {}

public record OrderDetailsView(
        UUID orderId,
        String clientOrderId,
        List<OrderItemView> items) {}

@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderDetailsView getDetails(UUID id) {
        OrderEntity order = orders.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

        List<OrderItemView> items = order.getItems().stream()
                .map(i -> new OrderItemView(i.getSku(), i.getQuantity()))
                .toList();

        return new OrderDetailsView(
                order.getId(), order.getClientOrderId(), items);
    }
}
~~~

This assumes repository, domain exception, imports, and entity mappings are defined accordingly. DTO fields hold plain Java values with no Hibernate lazy proxies left for Jackson to stumble over after the service returns.

If item lists can grow huge, avoid loading all items unboundedly into a `List`; use projections, pagination, or targeted queries matching the contract.

## 6. N+1 Queries: Lazy Loading Works, Yet Total SQL Explodes

### 6.1. A Common Scenario

Suppose we load 100 orders:

~~~java
List<OrderEntity> orders = orderRepository.findAll();

for (OrderEntity order : orders) {
    totalItems += order.getItems().size();
}
~~~

When `items` is lazy and unloaded, Hibernate can execute:

~~~text
1 query loading 100 orders
+ 100 queries loading items per order
= 101 queries
~~~

This is an **illustrative N+1 example**; exact SQL counts vary with batch fetching, caching, or fetch strategies. An integration test with only one order will never catch N+1, because N+1 needs enough rows to manifest.

### 6.2. Deliberate Solutions

| Approach | Strengths | Risks / Considerations |
| --- | --- | --- |
| `JOIN FETCH` | Loads needed associations in one optimized query | Collection joins multiply SQL rows; pagination may break/degrade |
| `@EntityGraph` | Declares fetch graph per repository use case | Still requires checking join strategy and row expansion |
| Batch fetching | Reduces query count when iterating lazy associations | Does not solve all projections; pick batch size carefully |
| DTO projection | Selects only fields needed by API/read model | Requires query/aggregation design; may duplicate parent columns |
| Two-phase query | Page parent IDs first, fetch related data second | Slightly more code; must preserve ordering/correlation |

Never set `FetchType.EAGER` across all relationships merely to silence one N+1. It triggers other N+1 paths, bloats every query with unwanted data, and lengthens transactions.

### 6.3. Repository Queries with Fetch Graphs

~~~java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByClientOrderId(String clientOrderId);

    @EntityGraph(attributePaths = "items")
    @Query("""
           select o from OrderEntity o
           where o.clientOrderId = :key
           """)
    Optional<OrderEntity> findDetailsByBusinessKey(@Param("key") String key);
}
~~~

Requires importing Spring Data `JpaRepository`, `@EntityGraph`, `@Query`, `@Param`, Java `Optional`, and `UUID`.

This models a **targeted read use case**: when the API needs items, the repository uses a query with the right graph. Use cases needing only order metadata call a separate query without loading the collection.

### 6.4. Caution with Fetch Joins and Pagination

Example:

~~~java
@Query("""
       select distinct o
       from OrderEntity o
       left join fetch o.items
       where o.status = :status
       """)
List<OrderEntity> findWithItems(@Param("status") String status);
~~~

This works for intentionally bounded result sets, though collection fetch joins multiply SQL rows. Combining collection fetch joins with `Pageable` forces the ORM to paginate in memory or log warnings/errors depending on version/config.

To paginate many orders:

1. Fetch a page of order IDs from the parent table.
2. Fetch items for those IDs via `IN (...)` or appropriate batching.
3. Assemble DTOs by ID, preserving page order and bounding memory.

Avoid simultaneously fetch-joining multiple bag collections in Hibernate if it triggers `MultipleBagFetchException` or massive Cartesian products. Measure real queries against PostgreSQL on sufficiently large fixtures rather than testing a single entity.

## 7. Cascade: Propagating Lifecycle Operations, Not "Same Transaction"

JPA `CascadeType` specifies which entity operations propagate across an association.

| Cascade | Typical Effect | Appropriate When |
| --- | --- | --- |
| `PERSIST` | Persisting parent also persists new related children | Parent owns creation lifecycle of new children |
| `MERGE` | Merging parent merges related child state | Controlled synchronization of detached graphs |
| `REMOVE` | Removing parent removes related children | Children have no independent existence after parent removal |
| `REFRESH` | Refreshes related entity state | Syncing from DB; watch for side effects |
| `DETACH` | Detaches related entities | Rarely needed explicitly |
| `ALL` | Includes all cascade types above | True composition/aggregate ownership |

Cascades **do not replace `@Transactional`**. Transactions are coordinated by the transaction manager; cascades merely dictate which entity operations propagate across the object graph.

### 7.1. Cascade on Order → Order Items

In this business model, line items are created and deleted alongside their order and are never shared across orders:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true,
    fetch = FetchType.LAZY)
private List<OrderItemEntity> items = new ArrayList<>();
~~~

This makes sense because line items are owned components of an order. Conversely, `ProductEntity` or `CustomerEntity` are referenced by many orders; **never** put `cascade = REMOVE` from order to product/customer if they live independently.

### 7.2. Anti-Pattern: Deleting a Customer When Deleting an Order

Wrong when customer is a separate aggregate:

~~~java
@ManyToOne(cascade = CascadeType.ALL)
@JoinColumn(name = "customer_id")
private CustomerEntity customer;
~~~

Deleting an order triggers `CascadeType.ALL` (including `REMOVE`), attempting to delete the customer. That is both logically wrong and triggers foreign key errors when the customer has other orders.

More appropriate:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private CustomerEntity customer;
~~~

Customers follow their own lifecycle, and test fixtures must create a valid customer before attaching orders. Never misuse cascades merely to shave lines off fixture setup.

### 7.3. `CascadeType.PERSIST` vs. `MERGE`

When a parent is managed and a new child is attached to a `PERSIST`-cascaded association, Hibernate persists the new child per flush rules. For detached graphs, `merge` returns a managed copy and cascades `MERGE` per mapping.

Tests should distinguish:

~~~text
Create:
  new parent + new children
  persist parent
  flush + clear
  query back → children exist

Update:
  load managed parent
  mutate owned child
  flush + clear
  query back → DB reflects change

Merge:
  detach graph, mutate detached copy
  merge returns managed instance
  flush + clear
  query back → state is accurate
~~~

Avoid pushing complex detached graphs through every service; most services are safer loading the managed aggregate by ID and mutating it purposefully inside a transaction.

## 8. Orphan Removal: When a Child Leaves an Owning Association

`orphanRemoval = true` applies to `@OneToOne` and `@OneToMany` associations expressing "a child no longer belonging to its parent must be deleted"—for example, removing a line item from an order:

~~~java
order.removeItem(itemId);
~~~

When `order` is managed, `orphanRemoval = true` is configured, and the collection is mutated properly, the ORM schedules a `DELETE` for the orphaned item row on flush.

### 8.1. Comparing `orphanRemoval`, `CascadeType.REMOVE`, and DB `ON DELETE CASCADE`

| Mechanism | When It Fires | Primary Action |
| --- | --- | --- |
| `CascadeType.REMOVE` | Removing parent entity | Propagates remove operation to related children per mapping |
| `orphanRemoval=true` | Child detached from owning parent association or parent removed per semantics | Deletes child no longer belonging to association |
| SQL `ON DELETE CASCADE` | Database deletes parent row referenced by FK | Database automatically deletes child rows per constraint |
| `collection.remove(...)` without `orphanRemoval` | Changes only object graph; SQL depends on owning side/mapping | Does not guarantee child row deletion |
| Service calls `repository.delete(child)` | Service explicitly invokes deletion | Deletes child via application logic |

`CascadeType.REMOVE` **does not delete a child merely because you removed it from a collection**. `orphanRemoval` specifically models "a child cannot exist without its owning parent".

Database `ON DELETE CASCADE` runs inside the DB and deletes rows even when Hibernate is unaware of loaded entities. That can leave stale objects in the persistence context/caches if native SQL and ORM operations mix without synchronization. Integration tests must verify the actual layer being used rather than conflating DB cascades with ORM cascades.

### 8.2. Use Orphan Removal Only When Children Lack Independent Lifecycles

Appropriate:

- Order → line items created/deleted with the order.
- Invoice → invoice lines.
- Draft document → draft sections exclusive to that draft.

Usually inappropriate:

- Order → customer.
- Enrollment → student.
- Order → catalog product.
- User → shared organization or shared permission entities.

If a child can move from parent A to parent B, `orphanRemoval` can fail the reassignment or delete the entity unexpectedly. Explicitly decide whether a child is strictly owned by a single aggregate.

### 8.3. Synchronize Both Sides of Bidirectional Associations

Given:

~~~java
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderItemEntity> items;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private OrderEntity order;
~~~

the `@ManyToOne` side with `@JoinColumn` is normally the **foreign key owning side**. `mappedBy` designates the collection as the inverse side.

To keep the Java graph consistent, use helper methods:

~~~java
public void addItem(OrderItemEntity item) {
    items.add(item);
    item.setOrder(this);
}

public void removeItem(OrderItemEntity item) {
    if (items.remove(item)) {
        item.setOrder(null);
    }
}
~~~

Use these helpers inside the appropriate lifecycle. When the parent is managed and `orphanRemoval=true`, setting `item.order = null` inside `removeItem` signals the link was severed; the ORM schedules `DELETE` rather than violating `order_id NOT NULL`.

**Never** set `item.order=null` while leaving it in the collection, or remove it from the collection while leaving the stale back-reference in memory. That leaves an inconsistent graph and confusing tests, even if a provider occasionally still emits SQL.

## 9. Complete Domain Example: `Order` and `OrderItem`

Below is a minimal model for integration testing using Jakarta Persistence (Spring Boot 3.x), application-assigned `UUID`s, and PostgreSQL. Each Java class belongs in its own file with matching imports.

### 9.1. `OrderEntity`

~~~java
package com.example.orders.persistence;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "client_order_id", nullable = false, unique = true)
    private String clientOrderId;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true,
        fetch = FetchType.LAZY)
    private List<OrderItemEntity> items = new ArrayList<>();

    protected OrderEntity() {}

    public OrderEntity(UUID id, String clientOrderId) {
        this.id = id;
        this.clientOrderId = clientOrderId;
    }

    public UUID getId() { return id; }

    public String getClientOrderId() { return clientOrderId; }

    public List<OrderItemEntity> getItems() {
        return Collections.unmodifiableList(items);
    }

    public void addItem(OrderItemEntity item) {
        if (item.getOrder() != null) {
            throw new IllegalArgumentException(
                    "Item already attached to an order");
        }
        items.add(item);
        item.setOrder(this);
    }

    public void removeItem(OrderItemEntity item) {
        if (items.remove(item)) {
            item.setOrder(null);
        }
    }
}
~~~

### 9.2. `OrderItemEntity`

~~~java
package com.example.orders.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "order_items")
public class OrderItemEntity {

    @Id
    private UUID id;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private OrderEntity order;

    protected OrderItemEntity() {}

    public OrderItemEntity(UUID id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }

    public UUID getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
    public OrderEntity getOrder() { return order; }

    void setOrder(OrderEntity order) {
        this.order = order;
    }
}
~~~

### 9.3. Notes on `equals`/`hashCode` and Java Collections

The example uses `List` without overriding `equals`/`hashCode` to preserve object-identity semantics when calling `removeItem(item)` with **the managed item instance** already in the collection.

In real systems, if overriding equality by ID, handle entities before ID assignment, proxy subclasses, and stable `hashCode`. Never blindly include bidirectional associations in `equals`, `hashCode`, or `toString`: that risks infinite recursion, unintended lazy loads, or N+1 queries.

Avoid Lombok `@Data` directly on bidirectional entities when generated `toString`/`equals`/`hashCode` traverse collections. Simply logging an entity in a test can initialize lazy collections and alter initial state observations.

### 9.4. Minimal PostgreSQL Schema

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    client_order_id VARCHAR(120) NOT NULL UNIQUE
);

CREATE TABLE order_items (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX idx_order_items_order_id
    ON order_items(order_id);
~~~

This schema illustrates the lesson's entities and tests. When applications use Flyway/Liquibase, schemas must come from **versioned product migrations**, never test-only DDL claiming to verify migrations. If projects add `status`, audit fields, tenant IDs, or triggers, update entities and fixtures accordingly.

The FK does not need `ON DELETE CASCADE` when Hibernate cascades handle deletion by design. You can use DB cascades intentionally, provided you account for ORM interactions.

## 10. JUnit + PostgreSQL Testcontainers Setup

### 10.1. Core Dependencies

In a Spring Boot project with compatible BOM/dependency management, core dependencies typically include:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

This fragment targets **Spring Boot 3.1+ with service connections**, not a complete POM. Manage versions via matching Spring Boot BOM and Testcontainers dependency management. On Testcontainers 2.x or newer Boot releases, verify matching artifact/module names instead of copying blindly.

If using the JUnit `@Container` extension instead of Spring-managed container beans, add test-scoped `org.testcontainers:junit-jupiter` and configure lifecycles accordingly. The example below uses a Spring container bean to bind container lifecycle to the Spring context.

### 10.2. Test Configuration Supplying PostgreSQL

~~~java
package com.example.orders.testsupport;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

With compatible Spring Boot service-connection support, the container is managed within the Spring test context and JDBC connection details are wired automatically into the datasource. Requires an active Docker runtime in CI.

**Practical prerequisite:** the application must provide matching schemas/migrations; Testcontainers only starts PostgreSQL and does not create `orders`/`order_items`. Whenever `@DataJpaTest` would otherwise spin up an embedded DB, add `@AutoConfigureTestDatabase(replace = NONE)` so it keeps the PostgreSQL datasource.

### 10.3. Do Not Use Embedded Databases as Oracles for All Mappings

H2 can miss PostgreSQL differences:

- `UUID`, native enums, JSONB, arrays.
- Constraint and index semantics.
- Collations and case sensitivity.
- Transaction isolation and locking.
- Generated IDs and dialect-specific DDL.
- Flush ordering and FK constraint behavior.

When verifying **orphan deletion, owning sides, SQL, and commit behavior for production databases**, PostgreSQL Testcontainers is far more trustworthy.

## 11. Testing `CascadeType.PERSIST`: New Parent Creates Real Children

### 11.1. JPA Slice Test

~~~java
package com.example.orders.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.orders.testsupport.PostgresIntegrationConfig;
import jakarta.persistence.EntityManager;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresIntegrationConfig.class)
class OrderCascadeIT {

    @Autowired EntityManager entityManager;

    @Test
    void persistParentAlsoPersistsOwnedItems() {
        UUID orderId = UUID.randomUUID();
        UUID firstItemId = UUID.randomUUID();
        UUID secondItemId = UUID.randomUUID();

        OrderEntity order = new OrderEntity(
                orderId, "it-" + UUID.randomUUID());

        order.addItem(new OrderItemEntity(
                firstItemId, "BOOK-001", 2));
        order.addItem(new OrderItemEntity(
                secondItemId, "BOOK-002", 1));

        entityManager.persist(order);
        entityManager.flush();
        entityManager.clear();

        OrderEntity loaded =
                entityManager.find(OrderEntity.class, orderId);

        assertThat(loaded).isNotNull();
        assertThat(loaded.getItems())
                .extracting(OrderItemEntity::getSku)
                .containsExactlyInAnyOrder("BOOK-001", "BOOK-002");

        assertThat(entityManager.find(
                OrderItemEntity.class, firstItemId)).isNotNull();
        assertThat(entityManager.find(
                OrderItemEntity.class, secondItemId)).isNotNull();
    }
}
~~~

### 11.2. What Does This Test Verify?

- `cascade=PERSIST` inside `CascadeType.ALL` persists children when persisting the parent.
- Owning side (`OrderItemEntity.order`) and FK mappings align.
- SQL inserts ran on flush and reload cleanly after clear.
- Both item rows exist in PostgreSQL **inside the test transaction**.

Unproven: durable commit, controller calling service properly, Kafka receiving events, or rows surviving `@DataJpaTest` rollback.

### 11.3. An Easily Broken Test

~~~java
entityManager.persist(order);
assertThat(order.getItems()).hasSize(2);
~~~

This test passes even if `cascade=PERSIST` is deleted from the mapping, because the Java collection already holds both objects. Flush, clear, and reload—or query by IDs from the DB—to verify.

## 12. Testing `orphanRemoval`: Removing an Item Without Deleting the Order

### 12.1. Case to Protect

Given an order with items A and B, When the service removes A from the order, Then:

- The order still exists.
- Item A is absent from the database after flush/commit.
- Item B remains and belongs to the order.
- Unrelated orders' items remain untouched.
- Changes execute inside an appropriate transaction.

### 12.2. JPA Slice Test

~~~java
@Test
void removingOwnedItemDeletesItsRow() {
    UUID orderId = UUID.randomUUID();
    UUID removedId = UUID.randomUUID();
    UUID keptId = UUID.randomUUID();

    OrderEntity order = new OrderEntity(
            orderId, "it-" + UUID.randomUUID());
    order.addItem(new OrderItemEntity(removedId, "A", 1));
    order.addItem(new OrderItemEntity(keptId, "B", 1));

    entityManager.persist(order);
    entityManager.flush();
    entityManager.clear();

    OrderEntity managed =
            entityManager.find(OrderEntity.class, orderId);

    OrderItemEntity itemToRemove = managed.getItems().stream()
            .filter(item -> item.getId().equals(removedId))
            .findFirst()
            .orElseThrow();

    managed.removeItem(itemToRemove);
    entityManager.flush();
    entityManager.clear();

    assertThat(entityManager.find(
            OrderItemEntity.class, removedId)).isNull();

    assertThat(entityManager.find(
            OrderItemEntity.class, keptId)).isNotNull();

    assertThat(entityManager.find(
            OrderEntity.class, orderId)).isNotNull();
}
~~~

This is an **additional method inside the `EntityManager` test class** from Section 11, not a standalone Java class.

### 12.3. Why Must You Flush and Clear?

If you only assert:

~~~java
assertThat(managed.getItems()).hasSize(1);
~~~

you are inspecting the in-memory object graph you just mutated. Even with broken `orphanRemoval`, that assertion passes. `flush` forces the ORM to emit SQL; `clear` ensures subsequent `find` calls read from the database rather than returning stale managed objects.

Still, inside a rolling-back `@DataJpaTest`, post-`flush/clear` reads occur inside the test transaction. They prove **in-transaction post-SQL state**, not cross-request commits.

### 12.4. What If `orphanRemoval=true` Is Missing?

If the mapping sets `cascade=ALL` without `orphanRemoval`, removing an item from the collection **does not delete the child row**. If the helper also sets `item.order=null` while `order_id` is `NOT NULL`, the ORM may try to `UPDATE` the FK to `NULL` and hit a database error. Exact behavior depends on owning side, provider, and mapping, yet the core lesson holds: **cascade REMOVE is not orphan removal**.

Write a negative test or verify mappings explicitly instead of assuming `collection.remove` always emits `DELETE`.

## 13. Testing `CascadeType.REMOVE`: Deleting Aggregates, Preserving Shared Entities

### 13.1. Deleting an Order and Owned Items

~~~java
@Test
void removingParentRemovesAllOwnedItems() {
    UUID orderId = UUID.randomUUID();
    UUID itemId = UUID.randomUUID();

    OrderEntity order = new OrderEntity(
            orderId, "it-" + UUID.randomUUID());
    order.addItem(new OrderItemEntity(itemId, "BOOK-001", 1));

    entityManager.persist(order);
    entityManager.flush();
    entityManager.clear();

    OrderEntity managed =
            entityManager.find(OrderEntity.class, orderId);
    entityManager.remove(managed);
    entityManager.flush();
    entityManager.clear();

    assertThat(entityManager.find(
            OrderEntity.class, orderId)).isNull();
    assertThat(entityManager.find(
            OrderItemEntity.class, itemId)).isNull();
}
~~~

With `CascadeType.ALL` on order → items and proper ownership mapping, this test verifies the ORM deletes both parent and children. Never put cascade `REMOVE` toward customers or products merely referenced by orders.

### 13.2. What If Children Are Shared by Multiple Parents?

Shared ownership has different semantics. For example, `ProductEntity` is referenced by many orders. Deleting an order **must never** delete the catalog product. Test this by creating a product shared across two orders, deleting one order, and verifying both the product and the second order survive.

This is a high-value regression test: a misplaced `cascade=ALL` can cause catastrophic data loss or FK violations in production.

### 13.3. DB FK Cascades Differ from Hibernate Cascades

If schema defines:

~~~sql
FOREIGN KEY (order_id)
REFERENCES orders(id)
ON DELETE CASCADE
~~~

the database deletes child rows when a parent row is deleted directly. That does not prove Hibernate cascades are declared properly; conversely, Hibernate can delete entities even when the DB FK lacks `ON DELETE CASCADE`.

If both mechanisms are enabled, test that they interact safely when the persistence context already holds loaded children. Never deduce Java object state solely from PostgreSQL deleting a row.

## 14. Session Boundaries: Reproducing `LazyInitializationException` Properly

### 14.1. Do Not Let `@DataJpaTest` Transactions Mask the Bug

In `@DataJpaTest`, test methods typically run inside an open test-managed transaction with managed entities. Calling `order.getItems()` succeeds seamlessly; such a test **fails to simulate** controllers serializing entities after a service transaction has closed.

To reproduce the boundary even in a repository test:

1. Persist fixture, flush, clear.
2. Reload order with the lazy collection uninitialized.
3. Verify the collection is uninitialized without iterating it.
4. Detach the entity or close the context properly.
5. Access the collection and assert lazy loading fails.

### 14.2. Example Testing a Detached Lazy Collection

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.hibernate.Hibernate;
import org.hibernate.LazyInitializationException;

@Test
void lazyItemsCannotBeLoadedAfterDetach() {
    UUID orderId = UUID.randomUUID();
    OrderEntity order = new OrderEntity(
            orderId, "it-" + UUID.randomUUID());

    order.addItem(new OrderItemEntity(
            UUID.randomUUID(), "BOOK-001", 1));

    entityManager.persist(order);
    entityManager.flush();
    entityManager.clear();

    OrderEntity loaded =
            entityManager.find(OrderEntity.class, orderId);

    assertThat(Hibernate.isInitialized(
            loaded.getItems())).isFalse();

    entityManager.detach(loaded);

    assertThatThrownBy(() -> loaded.getItems().size())
            .isInstanceOf(LazyInitializationException.class);
}
~~~

This tests Hibernate-specific behavior with a lazy mapping and no fetch graph/initializer touching the collection earlier. Across providers/configs/versions, exact exception classes/wrappers can vary; adjust assertions if changing ORM providers.

**Lesson note:** this test simulates a detached boundary. It **does not replace** full API tests, because controller/service serialization and OSIV must still be tested directly.

### 14.3. When `LazyInitializationException` Does Not Appear

If the collection was initialized before detaching:

~~~java
loaded.getItems().size(); // initializes while managed
entityManager.detach(loaded);
int size = loaded.getItems().size(); // Succeeds.
~~~

That does not mean session boundaries are unimportant—it merely means the data was already in memory. When testing lazy boundaries, verify the association was truly uninitialized before detaching.

### 14.4. Do Not "Fix" Everything with `Hibernate.initialize` Everywhere

A workaround like:

~~~java
Hibernate.initialize(order.getItems());
return order;
~~~

may silence one API failure, yet it does not ensure optimal query plans, stable API DTOs, or prevent Jackson from touching other lazy relationships. When a use case needs order details, define an explicit fetch plan and return a DTO inside the transaction.

## 15. Full Integration Testing: API → Service → Session → PostgreSQL

### 15.1. Boundaries to Protect

A `@DataJpaTest` verifies mappings, cascades, and orphan deletion, yet it does not fully guard:

- `@Transactional` placed properly on service methods.
- Controllers invoking services through Spring proxies.
- Whether OSIV masks lazy loading.
- JSON serialization running after the service method completes.
- Transactions genuinely committing before HTTP success returns.
- Request validation and security mappings.
- Outbox or messaging side effects when required.

For those risks, write full integration tests with `@SpringBootTest` and a real database.

### 15.2. Service Creating Orders and Removing Items

~~~java
@Service
public class OrderCommandService {

    private final OrderRepository orders;

    public OrderCommandService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public UUID create(String clientOrderId,
                       List<NewItemCommand> newItems) {
        OrderEntity order = new OrderEntity(
                UUID.randomUUID(), clientOrderId);

        for (NewItemCommand cmd : newItems) {
            order.addItem(new OrderItemEntity(
                    UUID.randomUUID(), cmd.sku(), cmd.quantity()));
        }

        orders.save(order);
        return order.getId();
    }

    @Transactional
    public void removeItem(UUID orderId, UUID itemId) {
        OrderEntity order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        OrderItemEntity item = order.getItems().stream()
                .filter(i -> i.getId().equals(itemId))
                .findFirst()
                .orElseThrow(() -> new ItemNotFoundException(itemId));

        order.removeItem(item);
        // Managed aggregate; Hibernate dirty-checks on flush.
    }
}
~~~

`NewItemCommand`, domain exceptions, repository, and imports represent assumed application components. Ensure callers invoke methods through Spring proxies; internal self-invocation `this.removeItem(...)` within the same class skips transaction advice.

Where concurrency or optimistic locking applies, add `@Version` and concurrent update tests; when an order is modified concurrently, relying solely on orphan removal will not prevent lost updates.

### 15.3. GET Endpoint Returning a DTO Instead of an Entity

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderQueryController {

    private final OrderQueryService queries;

    public OrderQueryController(OrderQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public OrderDetailsView details(@PathVariable UUID id) {
        return queries.getDetails(id);
    }
}
~~~

The controller returns the DTO built inside `@Transactional(readOnly=true)` `OrderQueryService.getDetails` from Section 5. With OSIV off, Jackson needs no Hibernate Session to serialize the DTO.

### 15.4. Committing Test Fixtures Before Requests

One option to seed committed fixtures without placing `@Transactional` on the test method is `TransactionTemplate`:

~~~java
@Autowired TransactionTemplate transactions;
@Autowired OrderRepository orders;

UUID seedOrder() {
    return transactions.execute(status -> {
        OrderEntity order = new OrderEntity(
                UUID.randomUUID(), "it-" + UUID.randomUUID());

        order.addItem(new OrderItemEntity(
                UUID.randomUUID(), "BOOK-001", 2));

        return orders.save(order).getId();
    });
}
~~~

With `TransactionTemplate.execute(...)`, the callback executes inside a transaction and commits on successful exit (when starting a new transaction per configuration), making the fixture visible to subsequent HTTP requests. Make sure the test method has no enclosing outer transaction that `REQUIRED` propagation would join, delaying commit until the outer boundary.

Clean up by ID, or isolate DBs/schemas for destructive tests. Never `TRUNCATE` shared tables when suites run in parallel.

### 15.5. Full API Test with MockMvc and OSIV Off

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = "spring.jpa.open-in-view=false")
@AutoConfigureMockMvc
@Import(PostgresIntegrationConfig.class)
class OrderDetailsApiIT {

    @Autowired MockMvc mvc;
    @Autowired TransactionTemplate transactions;
    @Autowired OrderRepository orders;

    @Test
    void serializesItemsOutsideServiceTransaction() throws Exception {
        UUID orderId = transactions.execute(status -> {
            OrderEntity order = new OrderEntity(
                    UUID.randomUUID(), "it-" + UUID.randomUUID());

            order.addItem(new OrderItemEntity(
                    UUID.randomUUID(), "BOOK-001", 2));

            return orders.save(order).getId();
        });

        mvc.perform(get("/api/orders/{id}", orderId))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderId")
                        .value(orderId.toString()))
                .andExpect(jsonPath("$.items[0].sku")
                        .value("BOOK-001"))
                .andExpect(jsonPath("$.items[0].quantity")
                        .value(2));
    }
}
~~~

This requires `OrderQueryController`, `OrderQueryService`, and the DTO above to be scanned, along with security contexts/authorization if the API is secured. It is a **MockMvc integration test over the full Spring context**, not a socket-level HTTP test. For container/network/TLS behavior, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` with a real HTTP client.

### 15.6. Why Should the Test Method Avoid `@Transactional`?

When a test method carries `@Transactional`, synchronous `MockMvc` calls on the same thread often join the test-managed transaction. That can hide a service missing a commit boundary, rolling everything back afterward.

To prove **commit after an HTTP operation**, leave the test method non-transactional, seed fixtures in an independent transaction, and verify results post-request via another transaction/connection. For HTTP servers on separate threads, test transactions never roll back server commits anyway.

### 15.7. Testing Item Removal Through the API

Complete scenario:

~~~text
Given:
  Order O with items A and B committed in PostgreSQL.
  A and B have unique UUIDs and belong to O.
When:
  DELETE /api/orders/O/items/A.
Then:
  HTTP returns contracted status (e.g. 204).
  Independent DB query: item A is gone.
  Item B still exists and order O still exists.
  No items from other orders were deleted.
Finally:
  Clean up O, B, and test-owned fixture rows.
~~~

When the controller merely delegates and returns `204`, only UUID-scoped DB assertions prove orphan removal actually deleted the row. HTTP status alone is insufficient.

## 16. Rollbacks, Flushes, and Committed Data

### 16.1. `@DataJpaTest` Rolls Back at Method End by Default

~~~java
@DataJpaTest
class RepositoryIT {

    @Test
    void testMapping() {
        // Test-managed transaction is started.
        // SQL may flush.
        // After the method, transaction normally rolls back.
    }
}
~~~

This keeps tests from polluting each other when all operations stay within one transaction. However, it does not roll back external side effects:

- Kafka records already sent by producers.
- DB writes committed by consumers on other threads.
- Calls sent by HTTP clients to external providers.
- Independent transactions committed via `REQUIRES_NEW`.
- Non-transactional DB sequences/counters.
- Background jobs reading previously committed fixtures.

### 16.2. Distinguishing Three Assertion Levels

| Assertion | What You Can Conclude | What You Cannot Yet Conclude |
| --- | --- | --- |
| `order.getItems().size()==1` | Java collection holds 1 item | DB deleted the item |
| `flush; clear; find(itemId)==null` in test-managed tx | ORM ran SQL producing item absence inside transaction | Row deletion committed externally |
| After service/API completes, independent connection/tx finds no item | Data committed per boundary and isolation | Kafka/HTTP side effects completed |

Match assertions to the claim under test and avoid overstating what a test proved.

### 16.3. When Orphan Deletion Hits a Constraint Error

Suppose an item is still referenced via FK by another table. Orphan removal throws `DataIntegrityViolationException` or a matching Hibernate/JPA exception on flush. After a PostgreSQL constraint violation, the transaction is aborted: never issue further queries pretending it is healthy. In negative tests, expect the error and let rollback finish; inspect post-rollback state from an independent transaction/connection.

### 16.4. Flush Order and Constraints

Hibernate orders `INSERT`/`UPDATE`/`DELETE` statements via its `ActionQueue` to preserve referential integrity. Never assume Java statement order equals SQL execution order. When constraints demand specific insert/delete sequencing, test against real PostgreSQL and inspect SQL/constraint evidence. Design clean aggregate mutations or deliberate flush boundaries where required, rather than scattering `flush` throughout services to hide broken mappings.

## 17. Managing Sessions in Asynchronous Environments

### 17.1. JPA `EntityManager` Is Bound to Threads/Transactions

JPA/Hibernate `Session` is **not thread-safe** for arbitrary sharing across threads. In Spring, transactions and persistence contexts are normally thread-bound under JDBC/JPA transaction management.

Example:

~~~java
@Transactional(readOnly = true)
public OrderEntity loadEntity(UUID id) {
    return repository.findById(id).orElseThrow();
}
~~~

Passing that entity to an `@Async` method or Kafka listener running on another thread leaves lazy associations without an active session. Never pass managed entities as objects expected to "query the DB from any thread".

### 17.2. Safer Cross-Boundary Data Passing

- Pass the **ID** and let the consumer/job open its own transaction to load what it needs.
- Pass an **immutable DTO/event payload** fully populated inside the service transaction.
- Never serialize Hibernate proxies or bidirectional entity graphs into message payloads.
- Include explicit idempotency/correlation IDs for retries and duplicate deliveries.

~~~text
HTTP service transaction:
  Load order → map OrderCreatedEvent(orderId, clientOrderId)
  Write order + outbox inside transaction
  Commit

Publisher:
  Read committed outbox
  Send serialized DTO/event to Kafka

Consumer transaction:
  Receive event → load own aggregate by ID
  Update DB → commit
  Acknowledge offset per policy
~~~

Lazy loading should never act as an implicit cross-boundary communication channel.

### 17.3. Messaging Tests Still Need Committed Database Fixtures

If a test inserts an Order inside an uncommitted transaction and emits a Kafka event, a consumer on its own transaction cannot see the row by default. That is a fixture/transaction-boundary bug, not Hibernate "failing to lazy load".

Workflow:

1. Create fixtures.
2. Commit fixtures.
3. Verify consumer readiness if required by the scenario.
4. Publish the triggering event separately.
5. Await final state via bounded deadline polling.
6. Assert only rows/events owned by this test.
7. Clean up by ownership.

## 18. Concurrency and Optimistic Locking

Lazy loading, cascades, and orphan removal also interact with concurrent edits. Two requests can load the same order and each add or remove an item. Without a conflict policy, the second request can overwrite or drop the first request's edits.

### 18.1. Using `@Version` for Aggregate Conflict Detection

~~~java
@Version
@Column(name = "version", nullable = false)
private long version;
~~~

Add the `version` column to migrations and test concurrent updates across **two independent persistence contexts/transactions**.

Never point two Java variables at the same managed instance in one transaction and claim you tested concurrency. You need two genuinely conflicting transactions/connections coordinated with bounded barriers/latches and clean teardown.

### 18.2. Right Questions for Concurrent Line-Item Deletion

- If two clients delete item A concurrently, should the second receive `404`, idempotent `204`, or conflict?
- If one client deletes A while another changes A's quantity, how does optimistic locking detect it?
- If an order is deleted while a consumer handles a related event, how do FKs/transactions behave?
- If two clients simultaneously add items with the same SKU, which constraint or domain rule protects invariants?

A simple single-threaded `orphanRemoval` test proves none of these policies. Add concurrency tests **whenever these represent real business risks**.

## 19. Spring TestContext Cache and Testcontainers Lifecycle

### 19.1. Context Cache vs. Container Lifecycle

Spring TestContext caches `ApplicationContext` across test classes. If a PostgreSQL container managed by a **class-scoped** JUnit `@Container static` field stops when its class ends, a cached context's `DataSource` can keep pointing at the stopped container.

~~~text
Test class A:
  PostgreSQL container starts
  Spring context A loads, DataSource → mapped port P
  Test A completes
  JUnit extension stops container

Test class B:
  Spring context cache hit
  DataSource still points to P
  Query → Connection refused
~~~

Do not "fix" this with sleeps. Align the lifecycles: keep the container alive at least as long as every context referencing it, or close/rebuild contexts when connection endpoints genuinely change.

### 19.2. Appropriate Lifecycle Strategies

- **Spring-managed container bean** with `@ServiceConnection` on supported Spring Boot versions: container lifecycle matches the context using it.
- **Singleton per-JVM** when test infrastructure deliberately keeps one container across classes with shutdown cleanup.
- **Per-class container + dedicated context** when tests require a fresh/isolated DB per class, accepting startup cost.
- **Dedicated schema/database** for destructive or migration tests when sharing one container.

Never add `@DirtiesContext` merely to wipe order rows: it shuts down the Spring context without deleting rows in a living container. Likewise, do not invent per-class profiles/properties solely to force cache misses when the real issue is fixture hygiene.

### 19.3. Test Speed Must Never Sacrifice Semantics

You can reuse PostgreSQL and Spring contexts across large suites as long as each test uses unique `clientOrderId`, `orderId`, and `itemId` values. Never let Test A seed a shared customer that Test B deletes, and never `TRUNCATE` shared tables in parallel runs.

## 20. Diagnosing SQL and Query Counts in Integration Tests

### 20.1. Enable SQL Logs Deliberately

In Hibernate/Spring Boot tests, configure:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Parameter-bind logger names depend on Hibernate version; the configuration above matches Hibernate 6.x. Never enable `TRACE` parameter logging indiscriminately on production-like CI runs handling passwords, tokens, or sensitive data, as bound values appear in logs.

### 20.2. Measuring Query Counts Instead of Wall-Clock Time Only

A performance regression test can inspect Hibernate `Statistics`:

~~~java
SessionFactory sessionFactory =
        entityManager.getEntityManagerFactory()
                .unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.clear();

List<OrderEntity> orders = repository.findAll();
orders.forEach(o -> o.getItems().size());

long queries = statistics.getPrepareStatementCount();
~~~

**Limitation:** statistics are scoped to the shared `SessionFactory`; under parallel tests or background tasks, counts suffer cross-test noise. They also depend on `hibernate.generate_statistics` and do not always isolate a single request's logical queries.

Measure cleanly without false failures: run query-count checks sequentially, instrument the datasource/request scope, or attach a test SQL proxy. Use fixtures with dozens of orders so N+1 patterns stand out clearly.

### 20.3. Reading Logs Purposefully

| Observation | Question |
| --- | --- |
| SQL `SELECT` after service returns | Is OSIV/serialization triggering lazy loads? |
| 1 `SELECT orders` + N `SELECT order_items` | Is N+1 occurring? |
| `DELETE item` after `collection.remove` | Is orphan removal working properly? |
| `UPDATE order_id = null` | Are mappings, `orphanRemoval`, or owning side wrong? |
| `INSERT item` missing `order_id` | Were bidirectional helpers bypassed? |
| Exception on `flush` | Broken FK/unique constraint or lifecycle order? |
| Passes before flush, fails after flush | Were earlier assertions checking only in-memory state? |
| Context reloads repeatedly | Are test customizers/profiles/cache/container lifecycles shifting? |

Never look only at `BUILD SUCCESS` and conclude ORM mappings are sound. Integration test reports should demonstrate **the exact scenarios and boundaries executed**.

## 21. Symptom and Cause Reference Table

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| `LazyInitializationException` returning JSON | Detached entity, unloaded collection | Map DTO in transaction, explicit fetch plan; test with OSIV off |
| `DataJpaTest` passes yet API throws lazy error | Test context/transaction stayed open | Full API IT across service boundary |
| `collection.remove` passes yet DB keeps item | Missing `orphanRemoval`/owning-side sync/flush | Flush, clear, query real ID back |
| Deleting order deletes customer | Cascade `REMOVE` on shared association | Remove cascade `REMOVE`, test shared entity survival |
| Saving parent does not insert children | Missing cascade `PERSIST` or owning side unset | Test flush/clear and FK |
| Items appear only after calling getter | Lazy loading firing | Use fetch graph, test for N+1 |
| N+1 when listing orders | Missing fetch plan | Projections, batching, controlled fetch joins |
| `MultipleBagFetchException` | Fetching multiple bag collections at once | Split queries/fetch plans; avoid unbounded joins |
| JSON serialization infinite loop | Returning bidirectional entities directly | Map DTOs; never serialize entity graphs |
| Constraint violation on flush | SQL just ran; FK/unique/order wrong | Fix mappings and test on real PostgreSQL |
| Query still sees deleted entity | Persistence context cache / unflushed | Flush/clear and query DB directly |
| API test falsely rolls back | JUnit `@Transactional` masked commit | Seed committed fixtures; avoid test tx around request |
| CI Class B hits connection refused | Spring context reused stopped container's datasource | Align container/context lifecycles |
| Suite flakes when parallel | Shared fixtures, truncates, static mutable state | Unique UUIDs, owner-scoped cleanup |
| `@Version` fails to catch conflict | Single transaction test or broken mapping | Two-transaction test with barrier |
| Lazy query in Kafka consumer fails | Entity passed from HTTP thread to consumer | Pass ID/DTO; open dedicated consumer transaction |

## 22. Anti-Patterns to Avoid

### 22.1. Returning JPA Entities Directly from REST Controllers

Entity graphs embed lazy proxies, bidirectional links, and persistence metadata—not API contracts. Jackson can accidentally traverse everything, fire queries, hit closed sessions, or leak internal fields.

**Alternative:** build use-case DTOs/projections inside the transaction so API contracts remain independent of entity models.

### 22.2. Setting `EAGER` Everywhere to Silence Lazy Exceptions

That bloats query counts and fetched data unnecessarily. Use targeted fetch plans/queries/projections per use case instead of mutating global mappings to patch one controller failure.

### 22.3. Adding `@Transactional` to Every Test

Test transactions mask service commit boundaries and keep persistence contexts open. Use test-managed transactions for repository mapping slices where appropriate; for API/async/commit tests, inspect state past real transaction boundaries.

### 22.4. Using `@DirtiesContext` to Clean Up Data

Closing the Spring context does not delete rows inside PostgreSQL. Clean up by UUID/ownership, roll back at appropriate boundaries, or give destructive tests dedicated databases.

### 22.5. Putting `cascade = ALL` on Every Relationship

Cascade `REMOVE` on shared entities causes data loss or FK errors. Cascade only along aggregate ownership.

### 22.6. Using `orphanRemoval` for Independent Entities

Orphan removal models **composition ownership**, not domain deletion policies for entities shared across parents.

### 22.7. Reassigning Collection Fields Instead of Mutating Managed Collections

With Hibernate `orphanRemoval` collections, replacing the field with a `new ArrayList` can trigger "collection with cascade=all-delete-orphan was no longer referenced" or break provider tracking.

Keep collections encapsulated and expose controlled `addItem`/`removeItem`/`replaceItems` methods; `replaceItems` should diff against the managed collection instead of swapping references.

### 22.8. Asserting the Object Graph Without Checking SQL

`order.getItems().hasSize(1)` after removal observes only the Java list. For database guarantees, flush/clear/reload or inspect committed state from an independent transaction.

### 22.9. Letting `println` or Debuggers Initialize Lazy Associations

IDE debuggers, logging, Lombok `toString`, JSON serialization, or custom `equals` can traverse lazy collections; subsequent `Hibernate.isInitialized` checks then fail to reflect initial state.

### 22.10. Assuming DB `ON DELETE CASCADE` Equals Hibernate `orphanRemoval`

Both run at different layers. Test whichever behavior you rely on, and handle stale persistence contexts when mixing native SQL or DB triggers with ORM state.

## 23. Hands-On Exercises

### Exercise 1 — Distinguishing Lazy Boundaries

A `@DataJpaTest` loads an order and calls `order.getItems().size()` without issue. Production API returns the entity directly and throws `LazyInitializationException`.

**Question:** Why did the test pass? Write another test that catches the bug.

**Hint:** The test-managed transaction/persistence context stayed open. Persist, flush/clear, load lazily, detach, and access—or run a full API test with `spring.jpa.open-in-view=false`, returning DTOs past the service transaction.

### Exercise 2 — Cascade on Wrong Aggregate Ownership

`OrderEntity` declares:

~~~java
@ManyToOne(cascade = CascadeType.ALL)
private ProductEntity product;
~~~

Deleting one order either deletes a product used by three other orders or hits an FK error.

**Question:** Where is this mapping wrong? What is the minimal regression test?

**Hint:** Product is a shared aggregate independent of an order's lifecycle. Remove `REMOVE`/`ALL` cascades, attach one product to two orders, delete one order, and verify both the product and the remaining order survive.

### Exercise 3 — Orphan Removal and Owning Side

With `@OneToMany(mappedBy="order", orphanRemoval=true)`, a helper only calls `items.remove(item)` without `item.setOrder(null)`.

**Question:** Why does the object graph become inconsistent? How should the helper be written?

**Hint:** `@ManyToOne` owns the FK. Synchronize both sides, mutate the managed collection, and flush/clear/reload to verify the intended `DELETE`.

### Exercise 4 — False Positive Without Flush

Test:

~~~java
OrderEntity o = new OrderEntity(UUID.randomUUID(), "x");
o.addItem(new OrderItemEntity(UUID.randomUUID(), "SKU", 1));
entityManager.persist(o);
assertThat(o.getItems()).hasSize(1);
~~~

**Question:** Does this prove cascade persist and FKs work? What steps are missing?

**Hint:** No. `flush` to execute SQL, `clear` to leave the identity map, and reload order/items or query real IDs.

### Exercise 5 — Orphan Removal vs. Cascade `REMOVE`

Configured `cascade = {PERSIST, REMOVE}` with `orphanRemoval = false`. A test removes an item from the collection expecting PostgreSQL to delete the row.

**Question:** Is that expectation guaranteed?

**Hint:** No. Cascade `REMOVE` fires on parent removal, not collection removal. Decide whether `orphanRemoval` or explicit child deletion matches the domain semantics.

### Exercise 6 — N+1 on a List Endpoint

An API returns 150 orders with items. Logs show 1 order query and 150 item queries.

**Question:** Why does testing a single order hide this, and what are two practical fixes?

**Hint:** N+1 scales with N; seed multi-order fixtures and count queries; consider DTO projections, batch fetching, or two-phase fetches with pagination.

### Exercise 7 — Testing Uncommitted Transactions

A `@Transactional` test sends a MockMvc POST to create an order, sees the row via repository, and rolls back. The team concludes the endpoint commits properly.

**Question:** Which claim remains unproven? How should you rewrite it?

**Hint:** The test likely shared JUnit's transaction. Remove the outer test transaction, issue the request, and query the DB through an independent transaction, using ID-scoped fixtures/cleanup.

### Exercise 8 — Passing Entities to a Kafka Listener

An HTTP handler creates an Order and pushes `OrderEntity` onto an internal queue; a worker on another thread touches lazy items and crashes.

**Question:** What design change fixes this cleanly?

**Hint:** Publish a DTO/event containing needed IDs and fields—or just the order ID—and have the worker open its own transaction to load what it needs.

### Exercise 9 — Two Transactions Modifying One Order

Clients A and B load order version 1. A deletes item A; B updates item B's quantity. B commits after A.

**Question:** What lost-update or stale-state bugs can arise? How do you test them?

**Hint:** Use two independent persistence contexts/transactions and explicit concurrency control (`@Version`/locking). Assert conflict/merge policy and final database state after both operations.

### Exercise 10 — Debugging CI Failures Only in Full Suite

`OrderCascadeIT` passes alone, yet fails with `Connection refused` when run after another class. The suite uses a static `@Container` and Spring TestContext caching.

**Question:** Which two lifecycles need inspection, and how can you fix it?

**Hint:** Per-class PostgreSQL container vs. JVM-scoped Spring context cache; the container stops while the cached datasource remains alive. Bind container lifecycle to the Spring context, keep a JVM-wide singleton container, or separate contexts at matching boundaries.

## 24. Persistence/ORM Integration Test Review Checklist

- [ ] Knows whether entities are transient, managed, detached, or removed at each observation point.
- [ ] Knows which transactions are test-managed vs. owned by services/application.
- [ ] Distinguishes flush from commit; never claims committed persistence solely from `flush`.
- [ ] Uses `flush`/`clear` or matching DB probes for mapping, cascade, and orphan-removal checks.
- [ ] Tests use real PostgreSQL when behavior depends on FKs, constraints, dialects, or transactions.
- [ ] Schemas come from application-compatible migrations, never masked by test-only DDL.
- [ ] `LAZY`/`EAGER` fetch settings are intentional rather than accidental defaults.
- [ ] `@ManyToOne` is not unintentionally `EAGER` where N+1 or graph bloat poses risks.
- [ ] Never returns raw entity graphs when API contracts specify DTOs.
- [ ] With OSIV on or off, tests reflect the exact policy and boundary under protection.
- [ ] Fetch plans fit each use case, avoiding uncontrolled collection fetch joins with pagination.
- [ ] Never sets `CascadeType.ALL` from aggregates toward shared entities with independent lifecycles.
- [ ] Distinguishes `CascadeType.REMOVE`, `orphanRemoval`, and FK `ON DELETE CASCADE`.
- [ ] Bidirectional helpers keep owning side and inverse collection consistent.
- [ ] Never swaps out Hibernate-managed collection references arbitrarily.
- [ ] Negative constraint tests never keep querying inside an aborted PostgreSQL transaction.
- [ ] Fixtures use distinct `clientOrderId`, `orderId`, and `itemId` values with no cross-test dependencies.
- [ ] Cleanup affects only test-owned rows; never truncates shared tables in parallel runs.
- [ ] API/service tests inspect state after the appropriate transaction boundary.
- [ ] Async consumers receive IDs/DTOs instead of relying on cross-thread Hibernate lazy proxies.
- [ ] N+1 checks use sufficiently large N and SQL stats unpolluted by parallel tests.
- [ ] Context cache and Testcontainers lifecycles never leave datasources targeting stopped containers.
- [ ] Concurrency scenarios use independent transactions and persistence contexts.
- [ ] CI captures SQL logs, exception chains, transaction traces, and test IDs for failure triage.
- [ ] Tests never pass falsely by asserting only against managed object graphs.

## 25. Summary

**Lazy loading** governs when related data loads, yet loading succeeds only while entity state and an active persistence context/session permit it. **Cascades** propagate lifecycle actions along ownership links; **orphan removal** deletes owned children severed from their parent association. **Session boundaries** and **transaction boundaries** are distinct, and both differ from HTTP response serialization and async consumer processing.

To verify these mechanisms reliably, never stop at assertions on Java lists. Run JPA/Hibernate against real PostgreSQL, **flush and clear to re-observe state**, verify exact FKs and rows created or removed, and use full integration tests when proving commits, service orchestration, API JSON, or messaging behavior.

Sound designs pick per-use-case fetch plans, cross API boundaries with DTOs, scope `cascade`/`orphanRemoval` strictly within aggregate ownership, isolate fixtures by ID, and align Testcontainers with Spring TestContext. Doing so catches real ORM defects instead of producing false greens inside transactions, keeping suites deterministic and diagnosable in CI.
