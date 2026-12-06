# LazyInitializationException and Closed Context Boundaries in Hibernate ORM

Hibernate ORM typically defers loading associations until the application actually needs them. **Lazy loading** allows a query to retrieve only the entity and the data needed at that moment, rather than always loading the entire object graph. In return, a lazy proxy or collection can only be initialized while Hibernate still has an appropriate **Session/persistence context** to execute the query.

If the application keeps an entity after the context has closed and then accesses an unloaded association, Hibernate can throw:

```text
org.hibernate.LazyInitializationException:
    could not initialize proxy - no Session
```

or:

```text
org.hibernate.LazyInitializationException:
    failed to lazily initialize a collection of role:
    com.example.Order.lines: could not initialize proxy - no Session
```

This is a signature Hibernate error, usually signaling that code accessed lazy data **outside the scope of a persistence context capable of serving the load**. The Java entity is still in memory; fields already loaded can still be read. The problem lies in an uninitialized lazy association or attribute that requires additional SQL while the Session is closed or the entity is no longer attached to an appropriate Session.

The sustainable solution is to clearly determine **which data each use case needs**, load that data within an appropriate transaction/persistence context, and then convert it into a DTO or return a fully prepared result. This lesson explains proxies and lazy collections, Session lifecycle, root causes of the error, how to design fetch plans, the role of transactions and Open Session in View (OSIV), and workarounds that should not be abused.

## 1. Lazy Loading and Why Hibernate Needs a Session

Suppose there is an order entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public UUID getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

When executing:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
```

Hibernate can load `purchase_orders` data without loading `customer` or `order_lines` rows yet. It holds a proxy for a to-one association or a persistent collection wrapper for a collection association. When code first accesses data that needs loading, Hibernate uses the Session to query the database.

Example:

```java
String customerName = order.getCustomer().getName();

for (OrderLine line : order.getLines()) {
    System.out.println(line.getQuantity());
}
```

If the Session is still active and the association is not yet loaded, Hibernate can emit additional SELECTs. If the Session is closed, Hibernate no longer has a context to execute those SELECTs and can throw `LazyInitializationException`.

### 1.1. Lazy Means Deferred Loading, Not No Loading

`FetchType.LAZY` means the provider is permitted to defer loading an association/attribute according to mapping semantics. When code accesses the association, the provider can initialize it.

Lazy loading does not mean:

- The association is never loaded.
- The entity only holds an ID and other attributes cannot be accessed.
- Hibernate automatically finds any arbitrary Session to load data after the original Session closes.
- Every getter access runs SQL.
- A lazy association is always loaded with exactly one SELECT.

If the entity or association has already been loaded in the persistence context, accessing it usually requires no new query. Caches and the identity map can also change the actual number of SQL statements.

### 1.2. Why Must There Be a Session?

Hibernate needs a Session to:

- Know which persistence context the entity belongs to.
- Track identity and managed state.
- Execute SQL over an appropriate connection.
- Initialize proxies or collection wrappers.
- Apply mappings, filters, tenant context, and related mechanisms.
- Integrate data reading with transactions and caches.

A proxy is not an independent database connection. It is a placeholder object capable of asking the Session to load real data when needed.

## 2. How Do Proxies and Persistent Collections Work?

Hibernate can use two common forms of deferral.

### 2.1. Proxies for To-One Associations

For example `PurchaseOrder.customer`:

```java
Customer customer = order.getCustomer();
```

`customer` may be a proxy carrying Customer's identifier. When the application invokes an attribute needing real state, the proxy asks the Session to load the entity:

```java
String name = customer.getName();
```

If the Session is still open, Hibernate can execute a query equivalent to:

```sql
SELECT id, name, email
FROM customers
WHERE id = ?;
```

If the Session is closed and the proxy is uninitialized, calling `getName()` can trigger `LazyInitializationException`.

Some operations needing only the identifier, such as reading the ID from a proxy, may not require initializing the proxy in common mappings/access strategies. However, do not treat this as a universal contract for every getter or mapping style; design code around data that has genuinely been loaded.

### 2.2. Persistent Collections for To-Many Associations

For `order.getLines()`, Hibernate usually uses a wrapper such as persistent bag/list/set to track collection state. The wrapper knows the collection's owner and role while deferring querying its elements.

Example:

```java
List<OrderLine> lines = order.getLines();
```

Obtaining the collection reference may not load all elements yet. However, operations such as:

```java
int count = order.getLines().size();

for (OrderLine line : order.getLines()) {
    // ...
}
```

may require initializing the collection. If the Session is closed, needing to load data will fail.

Depending on the collection type and operation, Hibernate may optimize certain checks with dedicated SQL without necessarily loading all elements. However, when the application needs to iterate child entities, data must be retrieved using a context still capable of executing queries.

### 2.3. Lazy Basic Attributes and Bytecode Enhancement

Beyond associations, Hibernate can also defer loading certain basic attributes, such as a large content field:

```java
@Basic(fetch = FetchType.LAZY)
@Column(columnDefinition = "text")
private String longDescription;
```

Lazy loading of basic attributes typically requires bytecode enhancement or appropriate configuration; annotations alone do not always produce the desired deferral behavior. When a lazy attribute has not been loaded, accessing it after the context closes can also lead to a lazy initialization error.

Do not confuse lazy associations with lazy basic fields. Proxy/field interception mechanisms and enhancement requirements can differ.

## 3. Persistence Context, Session, and Entity Lifecycle

In JPA, `EntityManager` manages a **persistence context**. In Hibernate, a persistence context is typically backed by a `Session`.

An entity can go through these states:

| State | Meaning |
|---|---|
| **Transient** | New object, not yet part of a persistence context |
| **Managed** | Entity currently managed by a context |
| **Detached** | Entity previously managed but no longer attached to the current context |
| **Removed** | Managed entity marked for deletion |

An entity can still exist on the Java heap after becoming detached. However, Hibernate no longer tracks changes and cannot automatically initialize lazy state through the old closed Session.

### 3.1. When EntityManager Closes

Resource-local example:

```java
EntityManager em = emf.createEntityManager();

PurchaseOrder order;
try {
    order = em.find(PurchaseOrder.class, orderId);
} finally {
    em.close();
}

// order is detached from the closed persistence context.
String customerName = order.getCustomer().getName();
```

After `em.close()`, the persistence context is no longer active. Already-loaded attributes remain inside the object. Uninitialized lazy associations cannot continue querying through the closed EntityManager.

If `customer` was fetched before closing, reading `customer.getName()` can work. If `lines` is uninitialized, iterating the collection can throw an error.

### 3.2. Closing a Session and Ending a Transaction Are Two Different Events

This distinction is critical:

- **A transaction ends** with commit or rollback.
- **Closing a Session/EntityManager** ends the persistence context and detaches entities from that context.

The two events often happen close together in resource-local or transaction-scoped EntityManager models, but they are not identical concepts.

A Session can remain open after a transaction ends. In that case, some lazy loading might still execute if the Session remains active, depending on state and configuration. Yet querying outside a business transaction can produce SQL at unexpected times, use auto-commit, or fail to share the same consistent snapshot.

Therefore, do not define this error simply as "the transaction already committed." The direct condition is usually **an uninitialized association being accessed when no appropriate Session remains**.

### 3.3. Clear, Detach, and Close Can All Make Entities Non-Managed

These operations:

```java
em.detach(order);
em.clear();
em.close();
```

have different effects:

- `detach(order)` detaches a specific entity from the persistence context; DETACH cascade can detach related entities as well.
- `clear()` detaches all managed entities from the context.
- `close()` closes the EntityManager and ends further use of that persistence context.

If an association is uninitialized, these operations can prevent subsequent accesses from lazy-loading via the old context.

### 3.4. Detached Entities Are Not Deleted from Memory

`order` is still a Java object. Loaded fields can still be read and used to construct a DTO. Only operations requiring Hibernate to load additional data encounter limitations.

Detached does not mean the object is broken; it simply means it is no longer a managed entity in the old context.

## 4. Reproducing LazyInitializationException

A typical example:

```java
public PurchaseOrder loadOrder(UUID id) {
    EntityManager em = emf.createEntityManager();

    try {
        return em.find(PurchaseOrder.class, id);
    } finally {
        em.close();
    }
}
```

Calling code:

```java
PurchaseOrder order = loadOrder(orderId);

// The EntityManager inside loadOrder has closed.
System.out.println(order.getLines().size());
```

If `lines` has not been initialized, Hibernate can throw:

```text
org.hibernate.LazyInitializationException:
    failed to lazily initialize a collection of role:
    PurchaseOrder.lines: could not initialize proxy - no Session
```

The error does not come from `size()` as a pure Java calculation. `size()` is requesting collection data that the wrapper does not have, so Hibernate needs a Session to fulfill it.

### 4.1. Same Entity, Initialized Association Can Be Read

```java
EntityManager em = emf.createEntityManager();

PurchaseOrder order;
try {
    order = em.find(PurchaseOrder.class, orderId);

    // Initialize collection while Session is still open.
    order.getLines().size();
} finally {
    em.close();
}

// Collection is loaded; in-memory state can be iterated.
for (OrderLine line : order.getLines()) {
    System.out.println(line.getQuantity());
}
```

This illustrates the difference between an initialized and an uninitialized association. However, calling `size()` to load a collection before closing the context can emit a separate query and is not optimal for every use case. It is usually better to design a clear query/fetch plan upfront.

### 4.2. The Error May Originate Inside a Getter, Mapper, or Serializer

Direct code might not call `getLines()`, yet another library might invoke it:

- JSON serializer.
- Bean mapper.
- Logging framework calling `toString()`.
- Debugger/watch expression.
- Template engine.
- GraphQL resolver.
- Object mapper using reflection/getters.
- Lombok-generated `equals`/`hashCode`.

The stack trace may point to the mapper or serializer, even though the root cause is a lazy attribute accessed after the context closed.

## 5. Service Transaction Boundaries Determine Where Data Is Loaded

A common pattern in Spring:

```java
@Service
public class OrderQueryService {

    private final PurchaseOrderRepository repository;

    public OrderQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public PurchaseOrder getOrder(UUID id) {
        return repository.findById(id).orElseThrow();
    }
}
```

Controller:

```java
@RestController
public class OrderController {

    private final OrderQueryService service;

    @GetMapping("/orders/{id}")
    public OrderResponse get(@PathVariable UUID id) {
        PurchaseOrder order = service.getOrder(id);

        return new OrderResponse(
            order.getId(),
            order.getCustomer().getName()
        );
    }
}
```

With a typical transaction-scoped persistence context, when `service.getOrder` returns, the transaction ends and the context may be unbound/closed. The controller accessing `order.customer.name` afterward can encounter `LazyInitializationException`.

### 5.1. Load Data and Convert to DTO Inside the Transaction

A clean approach:

```java
@Service
public class OrderQueryService {

    private final EntityManager em;

    public OrderQueryService(EntityManager em) {
        this.em = em;
    }

    @Transactional(readOnly = true)
    public OrderResponse getOrder(UUID id) {
        PurchaseOrder order = em.createQuery("""
            select o
            from PurchaseOrder o
            left join fetch o.customer
            where o.id = :id
            """, PurchaseOrder.class)
            .setParameter("id", id)
            .getSingleResult();

        List<OrderLineResponse> lines = order.getLines().stream()
            .map(line -> new OrderLineResponse(
                line.getProduct().getName(),
                line.getQuantity()
            ))
            .toList();

        return new OrderResponse(
            order.getId(),
            order.getCustomer().getName(),
            lines
        );
    }
}
```

This example assumes `customer` is fetched in the query; if `lines` and `lines.product` are needed, fetch them using an appropriate query/fetch plan. The DTO is built inside the transaction so the controller only serializes prepared data without accessing lazy entities.

### 5.2. Do Not Return Entities Expecting the Controller to Keep Loading

A query service should have a clear contract:

- Return a **DTO/read model** with all data needed by the caller.
- Or return entities only when the caller is guaranteed to operate within the same persistence context/transaction by deliberate design.

Returning entities out of a transaction and letting the controller freely call any getter blurs data-loading boundaries. This easily causes lazy exceptions, N+1, and exposure of attributes that should not be returned by the API.

## 6. Solution 1: JOIN FETCH for Needed Associations

JPQL/HQL `JOIN FETCH` lets you request loading associations in the same query.

Example loading order and customer:

```java
PurchaseOrder order = em.createQuery("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", orderId)
    .getSingleResult();
```

If the detail page needs both lines and product:

```java
PurchaseOrder order = em.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.customer
    left join fetch o.lines line
    left join fetch line.product
    where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", orderId)
    .getSingleResult();
```

When the query runs inside the transaction, the requested fetch associations are available for the service to map to DTOs before the context ends.

### 6.1. JOIN FETCH Is a Per-Query Choice

Advantages:

- The fetch plan lives right inside the JPQL/HQL.
- Easy to see which associations must be loaded.
- Can eliminate subsequent SELECTs.
- Useful for queries tailored to a specific use case.

Trade-offs:

- Queries can get complex with many associations.
- Joining collections multiplies SQL row counts.
- Not always suitable with pagination.
- Fetching multiple bags/collections can cause errors or Cartesian products.
- One fetch-join query does not automatically protect against serializing the entity after other unloaded data is touched.

### 6.2. DISTINCT and Duplicate Root Rows

When joining a collection, a single root can appear in multiple SQL rows. `distinct` in JPQL expresses the intent to return unique root entities in the result; how Hibernate handles duplicates depends on version and query. It does not eliminate the volume of rows the database must return from the join.

### 6.3. Do Not Fetch Every Association

If the page only displays the order code and customer name, there is no need to fetch lines, payments, shipments, audit events, and full history. Load only the data the screen needs.

## 7. Solution 2: EntityGraph to Define the Fetch Plan

Jakarta Persistence provides entity graphs to describe associations to load per use case.

Named graph:

```java
@Entity
@NamedEntityGraph(
    name = "PurchaseOrder.detail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "line-product"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "line-product",
            attributeNodes = @NamedAttributeNode("product")
        )
    }
)
public class PurchaseOrder {
    // Mapping.
}
```

Applying it:

```java
EntityGraph<?> graph = em.getEntityGraph(
    "PurchaseOrder.detail"
);

PurchaseOrder order = em.createQuery("""
    select o from PurchaseOrder o where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", orderId)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getSingleResult();
```

Entity graphs separate the fetch plan from the query. The query still determines root/filter/order; the graph defines which associations to fetch.

### 7.1. Fetch Graph and Load Graph

- `jakarta.persistence.fetchgraph` treats attributes in the graph as eager for that load, while undeclared attributes are treated as lazy per graph semantics.
- `jakarta.persistence.loadgraph` treats attributes in the graph as eager, while undeclared attributes keep their default mapping fetch behavior.

Providers may fetch additional state beyond the graph per the specification. An entity graph does not guarantee a single SQL JOIN.

### 7.2. Spring Data JPA @EntityGraph

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    @EntityGraph(
        value = "PurchaseOrder.detail",
        type = EntityGraph.EntityGraphType.FETCH
    )
    Optional<PurchaseOrder> findDetailedById(UUID id);
}
```

The service calls the repository within a transaction, then maps to DTO:

```java
@Transactional(readOnly = true)
public OrderResponse getDetail(UUID id) {
    PurchaseOrder order = repository.findDetailedById(id)
        .orElseThrow();

    return mapper.toResponse(order);
}
```

The mapper should only read associations present in the graph or loaded by another mechanism. Do not assume the graph loaded everything just because its name contains `detail`.

## 8. Solution 3: DTO Projection When an Entity Graph Is Not Needed

If the API only needs a few fields, a DTO projection is often cleaner and less risky than loading an entity and traversing associations.

Example:

```java
public record OrderSummary(
    UUID id,
    String status,
    String customerName
) {}
```

```java
List<OrderSummary> rows = em.createQuery("""
    select new com.example.orders.OrderSummary(
        o.id,
        o.status,
        c.name
    )
    from PurchaseOrder o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """, OrderSummary.class)
    .setParameter("status", "SUBMITTED")
    .getResultList();
```

Projections return the selected values and do not require maintaining a managed object graph for the controller to read further.

Use DTO projections when:

- Only a few columns are needed.
- Building lists, reports, or dashboards.
- Dirty checking on results is not needed.
- You want to control API responses and avoid entity serialization.
- Clean pagination is needed.

Use entities + fetch plans when the use case needs managed domain entities to execute business logic or needs many loaded associations.

## 9. Solution 4: Explicitly Initializing Associations While Context Is Open

Sometimes a use case needs a specific association without changing the overall query. It can be initialized while the Session is still active.

With Hibernate:

```java
import org.hibernate.Hibernate;

@Transactional(readOnly = true)
public void inspectOrder(UUID id) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);

    Hibernate.initialize(order.getLines());
}
```

`Hibernate.initialize` is a Hibernate-specific API. It requests initializing the proxy/collection if uninitialized and requires an appropriate open Session.

Checking:

```java
boolean loaded = Hibernate.isInitialized(order.getLines());
```

Jakarta Persistence has a portable API to check load state:

```java
boolean loaded = em.getEntityManagerFactory()
    .getPersistenceUnitUtil()
    .isLoaded(order, "lines");
```

`PersistenceUnitUtil.isLoaded` only checks state; it does not load the association itself.

### 9.1. Initialize Does Not Recursively Load Deep Graphs

`Hibernate.initialize(order.getLines())` loads the lines collection, but does not mean every `line.product.category` inside is also initialized. If the mapper continues accessing deep associations, further queries or lazy exceptions after context close can still occur.

Initialize the exact levels needed, or better yet, define the fetch plan right in the query.

### 9.2. Initializing Collections One by One Can Cause N+1

```java
for (PurchaseOrder order : orders) {
    Hibernate.initialize(order.getLines());
}
```

If there are 100 orders and each collection is loaded individually, 100 extra queries may be emitted. Consider fetch join, entity graph, batch fetching, or querying collections by root ID list.

## 10. Batch Fetching and Subselect Fetching

When needing to load many lazy associations for multiple roots, Hibernate offers strategies to reduce N+1.

### 10.1. @BatchSize

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
```

When multiple collections of the same role belonging to owners in the Session are awaiting initialization, Hibernate can load them in batches using a query with multiple owner IDs, depending on mapping and version.

`@BatchSize` reduces round-trips in some workloads; it does not guarantee collections load automatically before the Session closes. Code still needs to access them while the context is active.

### 10.2. @Fetch(SUBSELECT)

Hibernate supports a subselect fetching strategy in certain mappings:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines = new ArrayList<>();
```

When the collection is initialized, Hibernate can load collections of the same role for the related group of owners using one subselect instead of a separate SELECT per owner. Exact behavior depends on how the owners were loaded and the initial query.

Batch/subselect are query-count optimization strategies. They do not replace designing context boundaries and DTOs.

## 11. What Is Open Session in View (OSIV)?

**Open Session in View** is a pattern that keeps the persistence context/Session open throughout the lifecycle of a web request, typically via a filter or interceptor. Its original goal was to allow the view layer to access lazy associations after the service transaction ends.

Diagram:

```text
HTTP request starts
       |
       v
Open EntityManager / Session (OSIV)
       |
       v
Controller calls service
       |
       +-- transaction starts
       +-- query entity
       +-- transaction commits
       |
       v
Controller / serializer reads lazy association
       |
       +-- Session still open
       +-- can run additional SELECTs
       |
       v
HTTP response completes
       |
       v
Close EntityManager / Session
```

While the Session remains open, accessing lazy associations during serialization can succeed, so `LazyInitializationException` appears less often. Yet that does not mean data-fetching design is clean.

### 11.1. OSIV Does Not Mean the Transaction Remains Open

OSIV usually keeps the Session open across the request, but the service transaction may already have committed before the serializer reads associations. In that case, additional lazy queries can execute outside the original business transaction, depending on connection/transaction configuration.

Consequences:

- SQL is emitted in the controller/serialization layer.
- Queries are not within the same transaction snapshot as the preceding service operation.
- One request can generate many unexpected queries.
- Persistence contexts and resources are held longer.
- Data errors can surface late while rendering the response.

### 11.2. OSIV Can Hide N+1

Example controller returning entities:

```java
@GetMapping("/orders")
public List<PurchaseOrder> list() {
    return service.findOrders();
}
```

The serializer traverses `order.customer` and `order.lines`. With OSIV, lazy loads can succeed. Yet if there are 100 orders, the serializer can trigger many SELECTs.

The API looks like it works, yet performance depends on the number of entities and associations in the response.

### 11.3. OSIV and Response Consistency

The service transaction may read order at time T1. After the transaction ends, the serializer queries customer or lines at time T2. If data changes between those two points, the response can combine state read from different points in time.

This is not necessarily a bug in every system, but must be understood if the API requires a consistent snapshot.

### 11.4. Should OSIV Be Disabled?

That is an architectural decision. Disabling OSIV forces the application to load needed data inside transactions/services and usually helps detect code relying on lazy loading outside boundaries early. However, once disabled, endpoints currently returning entities may start throwing LazyInitializationException; you must migrate to DTOs/fetch plans beforehand or at the same time.

Do not simply turn off OSIV and treat every error as a Hibernate bug. Fix the data contract between service and controller.

## 12. Configuring OSIV in Spring Boot

Some Spring Boot applications may enable Open EntityManager in View by default or depending on version/starter. It can be configured explicitly in application properties:

```properties
spring.jpa.open-in-view=false
```

The property name belongs to Spring Boot. Default behavior and startup warnings may vary by version and project configuration; verify the actual runtime config.

When OSIV is disabled:

- The persistence context is bound to the transaction/use case per the transaction manager.
- Unloaded lazy associations should not be accessed after the service transaction ends.
- Service queries need to fetch the right data or map DTOs.
- Endpoints that previously relied inadvertently on lazy loading in the serializer must be adjusted.

Do not view `spring.jpa.open-in-view=false` as an automatic performance optimization. If queries/services still load oversized graphs or create N+1 inside transactions, performance can still be poor.

## 13. Do Not Rely on hibernate.enable_lazy_load_no_trans as a Default Fix

Hibernate has a native configuration:

```properties
hibernate.enable_lazy_load_no_trans=true
```

Depending on the Hibernate version, this setting allows certain lazy proxies/collections to be initialized outside the original transaction/session by opening a temporary Session or corresponding mechanism.

This should not be the default approach for new applications because:

- It can create hidden queries wherever code simply calls getters.
- It easily turns a single serialization into many individual queries.
- Loads can run in different transactions/connections from the original unit of work.
- It can create N+1 and increase connection overhead.
- Loaded data does not necessarily belong to the same snapshot as the previously fetched entity.
- Exceptions, transactions, and performance become hard to control at service boundaries.

It may be useful in some legacy applications with specific compatibility reasons, but it does not replace clear fetch plans and transaction boundaries.

**Do not enable this property just to make stack traces disappear.** If an association is required data for the response, load it intentionally before the context ends.

## 14. EntityGraph and FetchProfile Help Avoid Out-of-Context Lazy Access

Instead of letting the controller access associations arbitrarily, the service can define a fetch plan.

### 14.1. EntityGraph

```java
@EntityGraph(
    attributePaths = {"customer", "lines.product"},
    type = EntityGraph.EntityGraphType.FETCH
)
Optional<PurchaseOrder> findDetailedById(UUID id);
```

Service:

```java
@Transactional(readOnly = true)
public OrderDetailResponse detail(UUID id) {
    PurchaseOrder order = repository.findDetailedById(id)
        .orElseThrow();

    return toResponse(order);
}
```

EntityGraph is a Jakarta Persistence feature usable with Hibernate and other JPA providers. The graph describes associations to fetch; the provider may choose JOINs or secondary SELECTs.

### 14.2. Hibernate FetchProfile

A Hibernate-specific fetch profile can be enabled on the Session:

```java
Session session = em.unwrap(Session.class);
session.enableFetchProfile("customer-with-orders");

try {
    Customer customer = session.find(Customer.class, customerId);
    return toCustomerResponse(customer);
} finally {
    session.disableFetchProfile("customer-with-orders");
}
```

A fetch profile alters association fetch strategies within the Session scope. It is not a portable JPA API and does not create DTOs automatically.

### 14.3. EntityGraph Does Not Guarantee One SQL Statement

Even if the graph specifies customer, lines, and product, Hibernate may generate multiple SQL statements depending on cardinality, query, and provider strategy. What matters is that required associations are loaded before the service returns the DTO; then measure statement counts to avoid N+1.

## 15. LazyInitializationException in JSON Serialization

A common cause is returning entities directly from REST controllers:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder get(@PathVariable UUID id) {
    return orderService.get(id);
}
```

The JSON serializer may invoke getters:

```text
getId()
getCustomer()
    getName()
getLines()
    getProduct()
        getName()
```

If the persistence context is closed, uninitialized lazy associations can throw exceptions. If OSIV is still enabled, the serializer may trigger many queries instead of throwing.

### 15.1. JSON Circular References Are a Separate Issue

Bidirectional entities can create cycles:

```text
PurchaseOrder -> lines -> OrderLine -> order -> lines -> ...
```

The serializer can recurse infinitely or report a circular reference error. This is a separate object-graph/serialization issue, though lazy loading can complicate it further.

Do not confuse:

- `LazyInitializationException`: cannot initialize lazy data due to lacking an appropriate Session.
- JSON circular reference: serializer follows bidirectional associations endlessly.
- N+1: serializer or mapper triggers too many queries.
- Data exposure: entities with sensitive attributes get serialized unintentionally.

DTOs solve several issues because they contain only the data structure the API intends to expose.

### 15.2. Do Not Use @JsonIgnore as a General Fetch Solution

`@JsonIgnore` can stop a serializer from traversing a property, but does not make an association load when the service actually needs it. It only changes serialization. Using DTOs to define responses is usually clearer than controlling entity graphs with JSON annotations.

## 16. Lazy Loading in Mappers, equals, hashCode, and toString

A hard-to-find bug is code unintentionally accessing lazy associations.

### 16.1. Lombok @Data

`@Data` can generate `toString`, `equals`, and `hashCode` based on many fields. If an entity has lazy associations, logging or comparing objects can call getters and trigger data loading.

Example to avoid using indiscriminately:

```java
@Entity
@Data
public class PurchaseOrder {
    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

When a logger prints `order`, `toString()` may traverse `customer`/`lines`. After context close, it can throw LazyInitializationException; inside an open Session, it can cause N+1.

Define equality/string representations intentionally and avoid placing associations into an entity's `equals/hashCode/toString`.

### 16.2. Reflection Mappers

A mapper can automatically read every property, including associations not needed for the DTO. Configure mappings explicitly to used fields or write use-case-specific projections/service mappers.

### 16.3. Debuggers Can Also Call Getters

A watch expression such as `order.getLines()` can trigger lazy loading while debugging inside an open Session, or throw an exception when the Session is closed. Do not treat a debugger evaluation as proof that production code executes the right fetch plan.

## 17. Accessing Associations After Detach: What Is Still Usable?

Suppose:

```java
PurchaseOrder order = loadAndCloseEntityManager(orderId);
```

After the context closes:

| Operation | Possible outcome |
|---|---|
| `order.getId()` | Usually reads the existing identifier |
| `order.getStatus()` if loaded | Reads state already present on the object |
| `order.getCustomer().getName()` when customer is uninitialized | May throw LazyInitializationException |
| Iterating `order.getLines()` when collection is uninitialized | May throw LazyInitializationException |
| Iterating an initialized collection | Can use data already in memory |
| Accessing an unloaded deep association inside a line | May throw LazyInitializationException |
| Modifying fields of a detached entity | Modifies only the Java object; no dirty checking from the closed context |

The exact result depends on whether the attribute was initialized, proxy/access strategy, and how the entity was loaded.

### 17.1. No Need to Load Everything to Use a Detached Entity

If a response only needs ID and status, an entity that already loaded those two fields may be sufficient for DTO mapping after closing the context. Still, it is better to convert to DTO inside the transaction so you do not depend on assumptions about loaded state.

### 17.2. You Cannot "Attach" by Calling Getters

Calling getters does not reattach an entity to a Session. To continue persistence operations, use a managed entity in a new context or merge according to an appropriate contract. However, merge is not the solution for a read-only response that merely needs a few associations.

## 18. Can merge Be Used to Fix LazyInitializationException?

Usually **you should not use merge just to read lazy associations**.

Example:

```java
PurchaseOrder detached = loadAndClose(orderId);

PurchaseOrder managed = em.merge(detached);
String name = managed.getCustomer().getName();
```

Merge can merge detached state into a managed instance and cascade per mapping. However:

- It can copy stale state onto the current entity.
- It can cause unnecessary SELECTs/UPDATEs.
- MERGE cascade can traverse a broad graph.
- It risks overwriting newer changes if the detached object is stale.
- It is not an optimal way to build a response DTO.

If you only need to read details, load the root via a query with a fetch plan in a new read transaction. If you need to update, load the managed entity and apply a command. Only use merge when the use case genuinely needs controlled merging of detached state.

## 19. Opening a New EntityManager Does Not Automatically Initialize Old Proxies

A misconception:

```java
PurchaseOrder detached = loadAndClose(orderId);

EntityManager newEm = emf.createEntityManager();

try {
    // Does not make the old proxy automatically belong to newEm:
    detached.getLines().size();
} finally {
    newEm.close();
}
```

`detached` and its proxies/collections remain bound to the old closed context. Opening a new EntityManager does not automatically replace the Session inside the wrapper.

The right way is to reload the entity in the new context:

```java
EntityManager em = emf.createEntityManager();

try {
    PurchaseOrder managed = em.find(
        PurchaseOrder.class,
        orderId
    );

    // Load associations via query/fetch plan in the new context.
} finally {
    em.close();
}
```

Or use fetch join/entity graph directly in the query. Do not try to reuse an old persistent collection wrapper as if it were a context-transferable proxy.

## 20. Transaction Propagation and Self-Invocation in Spring

`@Transactional` does not apply automatically to every Java call. With common Spring proxy-based transaction management, method calls must pass through the appropriate proxy.

Example:

```java
@Service
public class OrderService {

    public OrderResponse get(UUID id) {
        return loadDetail(id); // Self-invocation.
    }

    @Transactional(readOnly = true)
    public OrderResponse loadDetail(UUID id) {
        // ...
    }
}
```

If `get` calls `loadDetail` directly on the same object, the internal call can bypass the transaction interceptor. As a result, a method that appears transactional actually lacks the desired boundary.

Place `@Transactional` on the entry point invoked via a Spring-managed bean/proxy, or extract the query use case into a separate service.

### 20.1. REQUIRED and an Existing Transaction

If a method joins an existing transaction with `REQUIRED` propagation, it usually shares the transaction and persistence context managed by the transaction manager. Entities loaded there can continue lazy-loading within the same context.

If the method runs standalone and the transaction ends before the caller accesses associations, entities can become detached.

### 20.2. REQUIRES_NEW Is Not a Way to Keep a Context Longer

`REQUIRES_NEW` creates an independent transaction per the transaction manager and does not automatically move entities from an old context to the new one. If the inner method returns an entity outward, the entity can still be detached once the inner transaction ends.

Do not use propagation to mask an unclear entity-returning contract.

## 21. Lazy Loading in Asynchronous Tasks and Other Threads

Standard Hibernate Sessions/EntityManagers are not thread-safe and should not be shared across threads.

Dangerous code:

```java
@Transactional
public void process(UUID orderId) {
    PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

    CompletableFuture.runAsync(() -> {
        // Different thread; should not use Session/EntityManager
        // or lazy proxies from the original transaction.
        order.getLines().forEach(this::processLine);
    });
}
```

The async task may run after the original transaction/context ends. Uninitialized lazy associations can throw LazyInitializationException; sharing a Session also poses unsafe concurrency risks.

### 21.1. Pass IDs or DTOs to Workers

A safer pattern:

```java
public record ProcessOrderCommand(UUID orderId) {}
```

The worker opens its own transaction and loads needed data:

```java
@Transactional
public void process(ProcessOrderCommand command) {
    PurchaseOrder order = repository.findForProcessing(
        command.orderId()
    ).orElseThrow();

    // Process inside the worker's persistence context.
}
```

Or the message contains only the immutable data needed. Do not send managed entities/proxies over message queues or threads as self-loading object graphs.

## 22. Entity Graphs, Fetch Profiles, and JOIN FETCH Do Not Guarantee All Data

A fetch plan should be designed per use case. For example, a graph has:

```text
PurchaseOrder
  +-- customer
  +-- lines
        +-- product
```

If the mapper continues accessing `line.product.category.parent` while the graph only loads up to product, deeper associations can still be lazy.

List the attribute paths the response/service actually reads. Then choose:

- JPQL/HQL JOIN FETCH.
- Jakarta Persistence EntityGraph.
- Hibernate FetchProfile.
- DTO projection.
- Separate queries by collection/ID if collections are large.

Do not name a graph `fullDetail` and assume it loads every possible association. Graph names should reflect a specific use-case contract.

### 22.1. Collection Fetch Joins and Pagination

Fetching collections in paginated queries can multiply SQL rows and affect root pagination. A pattern that is usually easier to control:

1. Paginate root IDs.
2. Load needed associations for the page's ID set.
3. Map DTOs inside the transaction.
4. Preserve the original ID list order if an `IN` query does not guarantee ordering.

If a collection is very large, load the collection separately with pagination instead of fetching all of it.

### 22.2. Multiple Collections Can Create Cartesian Products

Fetching lines, payments, and shipments together can multiply SQL rows. Resolving lazy exceptions with a fetch plan does not mean joining all associations in one query.

You can load parts via separate queries within the same read transaction if a consistent snapshot is needed, or build a dedicated read model.

## 23. Checking Load State and Initializing Associations

Hibernate provides:

```java
Hibernate.isInitialized(order.getLines());
```

to check whether a proxy/collection is initialized.

You can proactively initialize:

```java
Hibernate.initialize(order.getLines());
```

These two APIs are Hibernate-specific. For portable JPA code, there is `PersistenceUnitUtil.isLoaded`:

```java
boolean loaded = em.getEntityManagerFactory()
    .getPersistenceUnitUtil()
    .isLoaded(order, "lines");
```

`isLoaded` does not initialize the association. It only reports whether the attribute has been loaded per the provider.

### 23.1. Do Not Call initialize Outside Context

`Hibernate.initialize` does not reopen a closed Session and does not attach an old proxy to a new EntityManager. It needs a Session capable of serving initialization.

### 23.2. Do Not Use isInitialized in Business Logic

For example, do not let a domain method alter its business result depending on whether an association happens to be loaded:

```java
if (Hibernate.isInitialized(order.getLines())) {
    // Sum by lines.
} else {
    // Skip lines.
}
```

Fetch state is a persistence detail. Business behavior should rely on valid data supplied by the use case, not on whether an association happened to be initialized.

## 24. Logging, Exception Handling, and Where Errors Surface

LazyInitializationException usually appears right when accessing a proxy/collection, yet the directly offending code line may lie deep inside a mapper or serializer.

When debugging:

1. Identify the lazy association or attribute named in the exception.
2. Find where the entity was loaded.
3. Determine where the EntityManager/Session was created and closed/cleared/detached.
4. Inspect transaction boundaries of the service and caller.
5. Check whether the association was initialized before the context closed.
6. Find the getter/mapper/serializer/logging accessing the association.
7. Decide whether that data is truly needed in the response/use case or was accessed unintentionally.
8. Fix the fetch plan or DTO at the appropriate boundary.

Do not simply catch the exception:

```java
try {
    return order.getLines().size();
} catch (LazyInitializationException ex) {
    return 0;
}
```

This turns a persistence error into wrong data: the application may report zero lines even though the database actually has data. If the data is required, load it properly or return an appropriate business error.

### 24.1. Do Not Log Entity Graphs Directly

Instead of:

```java
log.info("Order: {}", order);
```

log the identifier and safe scalar fields:

```java
log.info("Processing orderId={}", order.getId());
```

Loggers should not inadvertently trigger `toString` on lazy associations or expose sensitive data.

## 25. LazyInitializationException and Read-Only Transactions

A query service often has:

```java
@Transactional(readOnly = true)
public OrderDetailResponse getDetail(UUID id) {
    // Load entity and map DTO.
}
```

`readOnly = true` is a hint/configuration for the transaction manager/provider; it does not automatically load lazy associations. Associations still require a clear fetch plan.

If a service merely returns an entity and the controller accesses associations after the transaction ends, read-only does not solve the problem. You must map to a DTO before returning or deliberately manage another persistence context.

Do not use `readOnly = true` as a substitute for transaction boundaries, and do not assume it forbids writes in every configuration.

## 26. Comparison of Approaches

| Approach | When appropriate | Limitations/warnings |
|---|---|---|
| **JOIN FETCH** | Specific query needs certain associations | Joining collections can multiply rows and affect pagination |
| **EntityGraph** | Fetch plan per use case, wanting JPA standard | Provider may fetch more or use multiple SQL statements |
| **FetchProfile** | Hibernate apps needing Session-scoped association overrides | Hibernate-specific, Session-scoped |
| **DTO projection** | Only certain fields needed for response/report | Does not return managed entities for dirty checking |
| **Hibernate.initialize** | Need to initialize a specific association in an open Session | Easy to cause N+1 if called repeatedly; fails on closed Sessions |
| **Batch fetching** | Multiple collections/proxies of the same role need group loading | Does not replace fetch boundaries; workload-dependent |
| **Open Session in View** | App accepts lazy loading in the web view and controls impact | Can hide N+1, run SQL outside transactions, and read across snapshots |
| **enable_lazy_load_no_trans** | Specific legacy situations with concrete justification | Hidden queries, temporary contexts, hard-to-control perf/consistency |
| **merge detached** | Need to merge detached state for updates | Not a read solution; can overwrite state and cascade widely |

### Usually Suitable Choices for REST APIs

- Lists: DTO projection or a minimal to-one graph.
- Details: EntityGraph/JOIN FETCH for needed associations, map DTO inside transaction.
- Large collections: separate paginated query.
- Background workers: pass ID/command, load entity inside worker's transaction.
- Domain updates: load managed aggregate and apply command; do not rely on out-of-context proxies.

## 27. Complete Example: Service Returning DTO Instead of Detached Entity

DTO:

```java
public record OrderLineResponse(
    String productName,
    int quantity
) {}

public record OrderDetailResponse(
    UUID id,
    String customerName,
    List<OrderLineResponse> lines
) {}
```

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    @EntityGraph(
        attributePaths = {"customer", "lines.product"},
        type = EntityGraph.EntityGraphType.FETCH
    )
    Optional<PurchaseOrder> findDetailedById(UUID id);
}
```

Service:

```java
@Service
public class OrderQueryService {

    private final PurchaseOrderRepository repository;

    public OrderQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderDetailResponse getDetail(UUID id) {
        PurchaseOrder order = repository.findDetailedById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        List<OrderLineResponse> lines = order.getLines().stream()
            .map(line -> new OrderLineResponse(
                line.getProduct().getName(),
                line.getQuantity()
            ))
            .toList();

        return new OrderDetailResponse(
            order.getId(),
            order.getCustomer().getName(),
            lines
        );
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQueryService service;

    public OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderDetailResponse get(@PathVariable UUID id) {
        return service.getDetail(id);
    }
}
```

In this flow:

1. The repository loads the root and associations per the entity graph.
2. The service reads associations while the transaction/persistence context is active.
3. The service converts data into a DTO.
4. The transaction ends.
5. The controller serializes the DTO, accessing no lazy proxies.

This is a clear contract: the caller receives response data, not an entity needing a Session to keep loading.

## 28. Testing Lazy Loading Behavior

When testing fetch boundaries, distinguish initialized state from still-lazy state.

### 28.1. Verifying Associations After the Service Returns a DTO

Invoke the service via the Spring bean/proxy and verify the DTO has complete data after the transaction ends. This is a more useful API contract test than just verifying an entity was returned.

### 28.2. Reproducing the Error in an Isolated Test

You can:

1. Open an EntityManager.
2. Load the root without fetching the collection.
3. Close the EntityManager.
4. Access the uninitialized collection.
5. Observe LazyInitializationException.

The test should control data and fetch plan to ensure the collection is genuinely uninitialized.

### 28.3. Checking Hibernate.isInitialized

In a Hibernate integration test:

```java
assertFalse(Hibernate.isInitialized(order.getLines()));
```

After a query with a fetch plan:

```java
assertTrue(Hibernate.isInitialized(order.getLines()));
```

Run in a fresh persistence context or clear state appropriately, because previously loaded entities may keep associations initialized.

### 28.4. Counting Queries to Detect N+1

A test with only one order usually fails to reveal N+1. Use multiple roots and multiple associations, then observe statement counts or Hibernate statistics. Results should reflect the real cardinality of the use case.

Do not use "the test no longer throws LazyInitializationException" as the sole criterion: OSIV or temporary sessions can make the exception vanish while still generating excessive queries.

## 29. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Returning entities from service and controller traverses lazy associations | LazyInitializationException when context closes | Map DTOs inside transaction |
| Enabling OSIV to hide all errors | Hidden SQL in serializer, N+1, and data read at different times | Explicit fetch plans, DTOs |
| Calling Hibernate.initialize after Session close | Still no Session to initialize | Load associations in a new context |
| Opening a new EntityManager and reusing old proxies | Proxies still belong to the closed context | Reload entity in the new context |
| Using merge to read a detached graph | State copy, cascade, unnecessary SELECT/UPDATE | Query/fetch plan in a read transaction |
| Making all associations EAGER | Over-fetching, complex queries, secondary N+1 | Appropriate LAZY mapping, fetch per use case |
| Mapper calls every getter | Unintentional lazy loading | Mappers/DTOs with explicit fields |
| Lombok toString/equals/hashCode traverses associations | Lazy loading or circular recursion | Exclude associations from those methods |
| Async task uses entity/proxy from another thread | Context not propagated, Session not thread-safe | Pass ID/DTO and load inside worker |
| Initializing collections per root | N+1 queries | EntityGraph, JOIN FETCH, batch fetching |
| Fetching all collections at once | Cartesian product / multiple bags | Split queries or use projections |
| Catching LazyInitializationException and returning empty collection | Wrong response data | Load data properly or return appropriate error |
| Assuming transaction commit equals Session close | Misidentifying error condition | Distinguish transaction lifecycle and Session lifecycle |

## 30. Process for Handling a Real Stack Trace

When encountering:

```text
org.hibernate.LazyInitializationException:
    could not initialize proxy - no Session
```

follow this flow:

1. **Identify the failing proxy/collection.** Read the role name in the exception if present.
2. **Find where the entity was loaded.** Which repository/service produced the object?
3. **Identify the context owner.** Which EntityManager/Session managed the object and when did the context close/clear/detach?
4. **Find the actual access point.** Controller, mapper, serializer, logger, debugger, or async worker?
5. **Determine whether the data is really needed.** Can the association be removed from the response?
6. **Choose a fetch plan.** DTO projection, EntityGraph, JOIN FETCH, FetchProfile, or separate query.
7. **Move data mapping into the appropriate boundary.** Usually the application/query service inside a transaction.
8. **Check cardinality and SQL count.** Avoid trading an exception for N+1.
9. **Check other call paths.** Self-invocation, other threads, OSIV, batch jobs, or caches.
10. **Verify the return contract.** Controller/consumer receives a DTO or prepared data without needing out-of-context lazy loads.

Do not fix by opening Sessions globally or catching and ignoring exceptions. Identify the use case and where the data is needed.

## 31. Takeaways

- **LazyInitializationException** is a Hibernate-specific exception, typically occurring when an uninitialized lazy proxy/collection/attribute is accessed with no appropriate Session remaining.
- A detached entity is still a Java object; already-loaded fields can still be read. Only missing lazy data requires additional queries.
- **Transaction ending and Session closing are not the same concept.** The direct condition is usually a context no longer capable of initializing the association.
- To-one proxies and persistent collections defer loading; getters, size, iteration, mappers, loggers, or serializers can all trigger loading.
- **Set fetch plans per use case** using JOIN FETCH, EntityGraph, or FetchProfile so needed data is loaded before the service returns.
- Use **DTO projections** when only certain fields are needed; map DTOs inside the transaction so controllers do not access lazy entities.
- `Hibernate.initialize` requires an open Session and initializes only the requested association; calling it repeatedly can cause N+1.
- Batch fetching and subselect fetching reduce query counts in some workloads, but do not replace boundaries.
- **OSIV keeps the Session open across the request**, which does not mean the service transaction stays open; it can hide lazy exceptions while creating hidden SQL, N+1, and data read at different points in time.
- Do not rely on `hibernate.enable_lazy_load_no_trans` as a default solution because it can create temporary contexts and hard-to-control queries.
- Do not use `merge` just to load associations of a detached entity; reload the entity using a query/fetch plan in a new context.
- Do not share Sessions/EntityManagers or proxies needing lazy loading across threads; pass IDs/DTOs and load in the worker's transaction.
- Avoid letting Lombok `toString`/`equals`/`hashCode`, mappers, or serializers unintentionally traverse lazy associations.
- When testing, verify **response data, initialized state, and SQL count**, because eliminating exceptions does not mean eliminating N+1.
- Separate lazy initialization errors, JSON circular references, N+1, and authorization issues; they may appear together yet are distinct problems.

**Conclusion:** Lazy loading allows Hibernate to fetch associations only when needed, but that capability is tied to the Session/persistence context lifecycle. Once the context closes, uninitialized proxies or collections cannot load data through the old context. The clean design is to **determine the data each use case needs, fetch it within an appropriate transaction, and return a prepared DTO/read model**. OSIV or temporary lazy loading may make errors appear less often, but they do not replace controlling fetch plans, transaction boundaries, and actual query counts.
