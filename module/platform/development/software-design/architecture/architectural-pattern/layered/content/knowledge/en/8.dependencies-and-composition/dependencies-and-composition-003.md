# Recognizing Limits When Business Logic Depends Directly on Storage Technology

In layered architecture, the business side needs to know which data must be read or modified to complete a use case. However, if business code depends directly on JPA, Hibernate, Spring Data, JDBC, or specific SQL statements, storage mechanics begin dictating how business logic is written and tested.

That dependency is not always wrong. A small CRUD application with few rules can use JPA entities and Spring Data repositories directly to reduce class count and mapping boilerplate. Limits appear when important rules, business lifecycles, or use case contracts become so tightly bound to storage details that changing the schema, ORM, or database spreads changes across many parts of the application.

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, aimed at learning how to organize software with layered architecture. The focus is on recognizing signs of coupling to storage technology, understanding the consequences, and choosing a level of separation suited to real complexity.

## 1. Distinguishing Business Logic from How Data Is Stored

Business logic describes what the system must do and which rules must always hold true. Storage technology describes how state is recorded and retrieved: tables, columns, foreign keys, SQL statements, entity mappings, transaction managers, and ORM mechanisms.

For example, in a sales system:

- Business rule: an already delivered order must not be cancelled through the standard cancellation flow.
- Business rule: the total amount must be calculated from line items and applied pricing policies.
- Application need: load the order, request cancellation, persist the new state, and return the result.
- Storage details: `orders` table, `order_items` table, `status` column, JPA relationships, and SQL queries.

Business rules can exist regardless of whether the system uses PostgreSQL, MySQL, another data store, or a fake storage adapter in tests. If a rule only works when an `EntityManager`, `JpaRepository`, or a specific SQL query is present, the boundary between business logic and storage has narrowed.

```mermaid
flowchart TB
    subgraph Core[Core of the application]
        A[Application use case]
        D[Domain model and rules]
        A --> D
    end
    subgraph Storage[Storage infrastructure details]
        P[Repository port]
        AD[JPA / JDBC Adapter]
        DB[(Database)]
        AD --> DB
    end
    A --> P
    AD -. implements contract .-> P
```

In a design with ports, the core expresses its need to read or save through a contract. The storage adapter depends on that contract to fulfill it using the chosen technology. At runtime, the application service still calls the adapter through the injected interface; the dependency direction in source code is kept pointing toward the contract.

## 2. Signs That Business Logic Depends Directly on Storage

Simply seeing JPA annotations does not mean the architecture is broken. One must examine whether storage technology is dictating business structure and behavior. Some common signs include:

### Business Classes Using Storage APIs Directly

```java
@Service
class CancelOrderService {
    @PersistenceContext
    private EntityManager entityManager;

    public void cancel(UUID orderId) {
        OrderEntity order = entityManager.find(OrderEntity.class, orderId);
        if (order == null) {
            throw new OrderNotFoundException();
        }
        order.setStatus("CANCELLED");
        entityManager.flush();
    }
}
```

A class named after a use case depends directly on `EntityManager`, entity mappings, and JPA's flush mechanism. It simultaneously orchestrates cancellation, accesses the persistence context, and mutates the storage representation. If later switching to JDBC, a remote storage service, or a fake repository in unit tests, this class must change.

### Business Rules Written Inside Queries or Adapters

For example, the condition on whether an order can be cancelled appears only inside an update SQL statement or an ORM callback. A background job or another API might bypass that condition. When a rule is enforced solely by a single query, different execution paths in the application easily produce inconsistent behavior.

Queries can perform filtering efficiently, yet business decisions must be expressed clearly and enforced at appropriate boundaries. If conditional updates are used to prevent race conditions, the update outcome must be interpreted into a business result; a SQL statement should not silently become the sole holder of rule semantics.

### Persistence Data Types Leaking into Use Case Contracts

A use case accepting `Pageable`, `Sort`, `JpaSpecificationExecutor`, `EntityManager`, or returning `OrderEntity` directly to a controller can cause both the core and the UI layer to depend on Spring Data/JPA. Such types are useful inside adapters, yet are not necessarily appropriate types for business contracts.

### Domain Model Shaped by the ORM

Entities may have to provide a no-arg constructor, public setters, bidirectional relationships, lazy proxies, cascades, or ORM-managed collections. If these requirements prevent objects from protecting invariants or force business rules to call `Hibernate.initialize`, `Session`, or `EntityManager`, the ORM has substantially influenced the domain model.

Some teams use JPA entities directly as the domain model. That approach can be acceptable when the model is simple and the team knowingly accepts the dependency. What must be evaluated is whether mapping requirements make the business design hard to understand, hard to test, or hard to change.

## 3. Consequences When Coupling Increases

| Consequence | Why It Happens | Signs in Daily Work |
|---|---|---|
| Hard to change storage technology | ORM APIs and data types appear across many classes | Switching JPA to JDBC requires editing use cases and domain |
| Hard to test rules independently | Instantiating business classes requires a Spring context, persistence context, or database | Unit tests must spin up a database just to verify a simple rule |
| Data model leakage | Columns, relationships, and entity mappings dictate application contracts | Controllers accept/return JPA entities or use table column names |
| Scattered rules | Logic sits in queries, entity listeners, services, and ORM callbacks | The same operation yields different outcomes depending on call path |
| Hard-to-trace ORM lifecycle bugs | Lazy loading, dirty checking, cascades, and transactions affect behavior | `LazyInitializationException`, N+1 queries, or unexpected writes |
| Widespread schema change impact | Many classes know table structures and query details | Changing a relation or column name breaks multiple use cases |

These consequences increase maintenance costs, yet do not mean every application must separate domain models from persistence models from day one. If an application has few rules, a short lifespan, and a single storage technology, the cost of introducing abstractions may exceed the benefits. The problem to solve is what practical obstacles coupling is currently causing.

## 4. Example: Separating Business Needs from JPA

Suppose the cancel order use case needs to load an order, ask the domain to check status, and save changes. Instead of having the application service call `EntityManager`, a repository port can be defined:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

This contract uses application or domain types `Order` and `OrderId`, without exposing `OrderEntity`, `EntityManager`, or `JpaRepository`. The application service orchestrates the use case:

```java
@Service
class CancelOrderService {
    private final OrderRepository orders;

    CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void cancel(OrderId orderId) {
        var order = orders.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        order.cancel();
        orders.save(order);
    }
}
```

Status rules reside in the domain model:

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public void cancel() {
        if (status == OrderStatus.SHIPPED || status == OrderStatus.DELIVERED) {
            throw new OrderCannotBeCancelledException();
        }
        if (status == OrderStatus.CANCELLED) {
            return;
        }
        status = OrderStatus.CANCELLED;
    }
}
```

The infrastructure adapter converts between the domain model and the JPA entity:

```java
@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository data;

    JpaOrderRepositoryAdapter(SpringDataOrderRepository data) {
        this.data = data;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return data.findById(id.value()).map(OrderMapper::toDomain);
    }

    @Override
    public void save(Order order) {
        data.save(OrderMapper.toEntity(order));
    }
}
```

`OrderMapper`, `OrderEntity`, and `SpringDataOrderRepository` are implementation details of the adapter. When changing mappings or storage technology, most changes are contained within the adapter and wiring configuration. The example omits constructors/factories, full field mappings, and concurrency handling details to focus on the boundary.

### Who Owns the Repository Port?

There is no mandatory rule that every repository interface must live in one specific package. If a repository expresses loading and saving aggregates in domain language, domain can own the contract. If the contract serves a single use case or returns projections shaped to application needs, application can own that port. In both cases, the infrastructure adapter depends on the interface to implement it.

What must be avoided is domain depending backward on an application service or infrastructure package merely to use a repository. Choose the contract location according to the meaning it represents, and keep dependency rules consistent.

## 5. ORM Details That Need Recognition

JPA/Hibernate brings many conveniences: object mapping, relationship management, dirty checking, lazy loading, and transaction integration. These conveniences also come with behaviors that must be understood well.

- **Lazy loading:** accessing a relationship may trigger additional queries. If accessed outside a persistence context, the application may encounter `LazyInitializationException`.
- **Dirty checking:** modifying a managed entity can be written on flush/commit even without calling `save` where a reader might expect. Thus understanding persistence context lifecycles is necessary.
- **Cascade and orphan removal:** operations on one entity can trigger inserts, updates, or deletes on related objects. Inappropriate configuration can cause unintended data modifications.
- **Proxies and ORM collections:** the actual runtime type may be a proxy or Hibernate-managed collection, affecting type checks, serialization, and equality comparisons.
- **Transactions:** `@Transactional` and Spring's transaction manager control persistence context scope. This annotation is also a framework dependency, though commonly accepted on application services as a pragmatic architectural decision.
- **Queries and pagination:** fetch joins on collections combined with pagination can multiply rows or force the ORM to paginate in memory. Projections or dedicated queries may be more appropriate.

Recognizing these behaviors helps the team decide which parts can use the ORM directly and which parts need an adapter or separate model. Not every application needs to strip JPA annotations from entities; the cost of that choice must simply be understood.

## 6. Testing When Business Logic Is Separated from Storage Technology

When domain does not require a database to enforce rules, unit tests can verify behavior directly:

```java
@Test
void cannotCancelDeliveredOrder() {
    var order = OrderFixture.deliveredOrder();

    assertThrows(OrderCannotBeCancelledException.class, order::cancel);
}
```

Application services can be tested with a fake repository to confirm orchestration: throwing an error when the order is not found; requesting save when cancellation is valid; not saving new state when domain rejects. These tests do not need to start JPA.

Adapters still require integration tests to verify mappings, queries, foreign keys, transactions, and actual database behavior. Testcontainers with the same database engine or a version close to production can be used. Unit tests cannot replace integration tests for details depending on ORM or SQL.

| Testing Level | Objective | Database Dependency? |
|---|---|---|
| Domain unit test | Invariants and business rules | No |
| Application unit test | Use case orchestration via repository port | No, uses fake/mock |
| Mapper test | Conversion between domain model and persistence model | Usually no |
| Repository integration test | Queries, mappings, transactions, and constraints | Yes |
| End-to-end test | Real flow from API to storage | Yes |

Separating boundaries does not mean skipping database tests. It lets each test type focus on the right risk: business rules are tested fast, while adapters are tested against real technology.

## 7. Costs of Separating Abstractions

A design with ports and adapters usually adds interfaces, adapters, mappers, and sometimes a separate persistence model. This introduces costs:

- More data types and conversion code to maintain.
- Need to decide clearly where transactions live and how adapters participate in transactions.
- Possibly writing custom queries to transform projections or aggregates.
- Newcomers need to understand additional boundaries and how Spring wires implementations.

In return, business logic depends less on the ORM, can be tested independently, and storage technology changes stay in a smaller scope. The value of abstractions grows when business rules are complex, multiple use cases share data, multiple adapters exist, or technology changes frequently.

| Context | Potentially Reasonable Choice | What to Watch |
|---|---|---|
| Small CRUD, few rules, one database | Use JPA entities and Spring Data directly in application service | Do not let controllers contain SQL or complex rules |
| Business logic with many invariants | More independent domain model, repository ports and adapters | Avoid creating meaningless abstractions |
| Multiple storage sources or integrations | Need-based ports, multiple adapters | Contracts must be stable and semantically clear |
| Complex read/reporting queries | Dedicated query ports or projections per use case | Do not load unnecessary aggregates |
| Need fast business rule testing | Pure domain and application ports | Still must have integration tests for adapters |

Do not separate merely because of a formal rule like "every interface must have a separate adapter." If an abstraction does not protect a boundary, aid testing, or make changes easier, it may merely make the codebase verbose. Nor should initial convenience allow all rules to be embedded into JPA entities or queries and become hard to untangle as the system grows.

## 8. Gradual Decoupling When a System Is Already Deeply Coupled

It is not necessary to rewrite the entire persistence layer to reduce coupling. You can proceed incrementally for a use case that changes frequently or is currently hard to test:

1. **Find leak points:** identify which business services import `EntityManager`, `JpaRepository`, `Pageable`, JPA entities, or raw SQL directly.
2. **Identify needs:** describe required operations in use case language, e.g., `loadOrder`, `saveOrder`, or `findOpenOrders`.
3. **Place contracts:** create repository/query ports on the side owning the need, using data types that do not leak ORM details when the benefit of separation is clear.
4. **Create adapters:** move existing queries into JPA/JDBC adapters and map data at the boundary.
5. **Preserve transaction boundaries:** determine transactions wrapping the use case or appropriate operations; verify rollbacks and concurrent updates.
6. **Test both sides:** unit test domain/application with fake data, integration test adapters against a database.
7. **Iterate as needed:** decouple remaining coupling points that continue to cause friction, avoiding new classes for every tiny query without clear benefit.

The composition root (typically Spring configuration and component scanning/DI) wires the application service with the adapter. Application does not instantiate `JpaOrderRepositoryAdapter` itself; it receives the interface via constructor. Assembly configuration is where concrete implementations are known.

## 9. Questions to Evaluate Coupling Level

When reviewing a module, try answering:

- Can the order cancellation rule be tested without starting Spring or a database?
- If replacing JPA with JDBC, which classes outside the adapter must be edited?
- Do controllers or application APIs return JPA entities, `Pageable`, or `Specification` directly?
- Are business rules scattered across services, queries, entity listeners, and ORM callbacks?
- Can table structures change without altering use case language?
- Is the cost of adding ports, mappers, and adapters proportional to the benefits the team needs?

You do not have to achieve a "zero technology dependency" answer for every question. The goal is to understand where dependencies lie, what costs they impose, and whether they are worth addressing right now.

Layered architecture helps separate presentation, application orchestration, business rules, and data access responsibilities. When business logic depends directly on storage technology, those boundaries blur and technical changes easily bleed into core rules. Recognizing limits accurately, choosing useful abstractions, and decoupling gradually as needed will keep the application easy to test and maintain without imposing the same level of complexity on every project.
