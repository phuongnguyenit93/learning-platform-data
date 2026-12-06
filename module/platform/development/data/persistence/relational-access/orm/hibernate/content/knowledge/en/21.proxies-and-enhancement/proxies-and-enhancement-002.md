# When Attribute Access Triggers Data Loading in Hibernate

Hibernate supports **lazy loading** to defer fetching parts of data that the current use case does not yet need. An entity can be loaded first while its associations remain uninitialized proxies or collection wrappers. When the application first reads the missing state, Hibernate can send additional SQL to the database.

Example:

```java
Order order = em.find(Order.class, orderId);

// The getter may only return a Customer proxy.
Customer customer = order.getCustomer();

// Reading actual state of the proxy can trigger a SELECT.
String name = customer.getName();
```

The key point is that **obtaining a reference to an attribute does not necessarily mean loading that attribute's data**. The `getCustomer()` getter may only return a proxy. It is the `getName()` call that makes Hibernate need Customer's state and initialize the proxy.

For collections, a getter may return a lazy wrapper; iterating the collection or requesting element data typically causes the wrapper to initialize. For basic attributes such as LOBs or large text, lazy loading usually requires appropriate bytecode enhancement.

This lesson explains which access moments can emit SQL, how to distinguish entity proxies, lazy collections, and lazy basic attributes, how to inspect initialized state, which Java operations inadvertently trigger data loading, N+1 queries, and how to design fetch plans per use case.

## 1. Lazy Loading Defers Data by Mechanism

Hibernate can hold different forms of representation:

- **Uninitialized entity proxy:** represents an entity with a known identifier but without full state yet.
- **Uninitialized collection wrapper:** represents a collection association without having read the elements yet.
- **Bytecode-enhanced entity:** an interceptor tracks attribute access and can load certain lazy attributes individually.
- **Initialized entity:** the required state according to the fetch plan has been loaded.

| Data form | Can obtaining the reference emit no SQL? | Access that typically triggers loading |
| --- | --- | --- |
| `@ManyToOne(fetch = LAZY)` | Yes, typically returns a proxy | Reading attributes other than the identifier of the related entity |
| `@OneToOne(fetch = LAZY)` | Possibly, depending on mapping/provider/enhancement | Reading state of the related entity |
| `@OneToMany(fetch = LAZY)` | Yes, typically returns a collection wrapper | Iterating or requesting collection data |
| `@ManyToMany(fetch = LAZY)` | Yes, typically returns a collection wrapper | Iterating or requesting collection data |
| `@ElementCollection(fetch = LAZY)` | Yes, typically returns a collection wrapper | Iterating or requesting elements |
| `@Basic(fetch = LAZY)` | Possibly, if provider and enhancement support it | Reading the lazy attribute |

**Lazy does not mean data is never loaded.** It shifts the loading moment to when the application needs that part of the state.

```mermaid
sequenceDiagram
    participant App as Application
    participant Hibernate
    participant DB as Database
    App->>Hibernate: find(Order, id)
    Hibernate->>DB: SELECT Order
    DB-->>Hibernate: Order row
    Hibernate-->>App: Order + Customer proxy
    App->>App: order.getCustomer()
    Note over App: Obtain proxy reference
    App->>Hibernate: customer.getName()
    Hibernate->>DB: SELECT Customer
    DB-->>Hibernate: Customer row
    Hibernate-->>App: Customer name
```

The diagram illustrates the common case. Fetch plans, caches, mappings, and Hibernate versions can alter the number of SQL statements.

## 2. Entity Proxy: Association Getter vs. Identifier Getter

Consider two entities:

```java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    public Customer getCustomer() {
        return customer;
    }
}
```

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    private String name;

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

When running:

```java
Order order = em.find(Order.class, orderId);
```

Hibernate can read the `orders` table row and create a proxy for `customer` from the `customer_id` foreign key. Because the identifier is already known, the provider can build a reference to Customer without reading the Customer row yet.

### Obtaining the Association Reference

```java
Customer customer = order.getCustomer();
```

This line usually only retrieves the reference held inside Order. It **does not necessarily emit a Customer SELECT**.

### Reading the Proxy's Identifier

```java
Long customerId = customer.getId();
```

With a standard Hibernate proxy, the identifier is usually already available from the foreign key, so the ID getter can be read without initializing the proxy. This is common behavior, but it should not be generalized to every getter or every mapping style. A custom ID getter with logic reading other state can still lead to initialization.

### Reading an Attribute That Needs Real State

```java
String customerName = customer.getName();
```

If the proxy is not yet initialized, Hibernate needs Customer's state and typically emits a SELECT.

Illustrative SQL:

```sql
SELECT o.id, o.customer_id
FROM orders o
WHERE o.id = ?;

SELECT c.id, c.name
FROM customers c
WHERE c.id = ?;
```

The two SELECTs appear at two different points in time. If Customer is already in the Persistence Context or L2 cache, accessing it may not require a new SELECT to the database.

## 3. Lazy Collections: The Getter Does Not Necessarily Load Elements

With a one-to-many relationship:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "purchaseOrder",
        fetch = FetchType.LAZY
    )
    private List<OrderLine> lines = new ArrayList<>();

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

Hibernate can place an unread collection wrapper into `lines`.

### Only Retrieving the Collection

```java
List<OrderLine> lines = order.getLines();
```

Typically, this line retrieves the lazy wrapper and has not yet loaded all `order_lines` rows.

### Iterating the Collection

```java
for (OrderLine line : order.getLines()) {
    System.out.println(line.getSku());
}
```

When the iterator needs the elements, Hibernate typically initializes the collection with a query:

```sql
SELECT l.id, l.purchase_order_id, l.sku, l.quantity
FROM order_lines l
WHERE l.purchase_order_id = ?;
```

One query can load multiple child rows for the same parent.

### Calling size, contains, or Getting an Element

```java
int count = order.getLines().size();
boolean contains = order.getLines().contains(target);
OrderLine first = order.getLines().get(0);
```

With standard lazy collections, these operations may require initializing the collection. Hibernate has extra-lazy mechanisms for certain mappings/operations where the provider can run specialized queries instead of loading all elements. Do not assume `size()` always runs `COUNT(*)` or always loads everything; check the mapping, configuration, and actual SQL.

### Copying a Collection Can Also Trigger Loading

```java
List<OrderLine> copy = new ArrayList<>(order.getLines());
```

The `ArrayList` constructor must iterate the input collection to copy elements. If the collection is uninitialized, this operation usually causes Hibernate to load the data.

A collection wrapper is not an independent copy; it is part of the persistence tracking mechanism.

## 4. Lazy Basic Attributes and Bytecode Enhancement

Lazy loading can also apply to basic attributes such as large text, LOBs, or data needed by only a few screens.

```java
@Entity
public class Document {

    @Id
    private Long id;

    private String title;

    @Lob
    @Basic(fetch = FetchType.LAZY)
    private String content;
}
```

`FetchType.LAZY` on `@Basic` is a hint in Jakarta Persistence. Providers are not required to defer every basic attribute in every configuration. Hibernate usually needs **bytecode enhancement** to reliably load basic attributes separately.

### When Enhancement Is Configured

When loading Document without needing content yet, the SQL might only fetch:

```sql
SELECT d.id, d.title
FROM documents d
WHERE d.id = ?;
```

When the application calls:

```java
String content = document.getContent();
```

Hibernate may emit a query to fetch the lazy attribute:

```sql
SELECT d.content
FROM documents d
WHERE d.id = ?;
```

This is an illustrative model. Hibernate can group multiple lazy attributes in the same lazy group; accessing one attribute can load other attributes in the same group.

### Without Enhancement

The provider may load the basic attribute immediately in the initial SELECT even though the mapping declares LAZY. Therefore, if you want to defer a large LOB, verify enhancement at build/runtime and observe the SQL. Do not rely solely on annotations.

Hibernate provides annotations like `@LazyGroup` in supported versions to group lazy attributes. Group attributes according to those typically used together and inspect the actual SQL statements.

## 5. Java Operations That Inadvertently Trigger Lazy Loading

Unexpected SQL often originates not from repository lines, but from helpers, logging, mappers, or serialization.

### Getters on Related Entities

```java
String customerName = order.getCustomer().getName();
```

Obtaining the Customer reference might not query yet; calling a getter that reads proxy state can initialize it.

### Iterating Collections in a Loop

```java
for (Order order : orders) {
    for (OrderLine line : order.getLines()) {
        process(line);
    }
}
```

If each collection is uninitialized, the loop can emit one query per Order.

### `toString()`

A hand-written or auto-generated `toString` method can read associations:

```java
@Override
public String toString() {
    return "Order{id=" + id
        + ", customer=" + customer
        + ", lines=" + lines + "}";
}
```

When a logger executes `log.debug("Order: {}", order)`, it can call `toString()` and initialize Customer/lines. If two entities reference each other, `toString` can also cause recursion.

Do not include lazy associations in an entity's `toString`. Display only the identifier and safe scalar fields.

### `equals()` and `hashCode()`

If equality is generated based on all fields:

```java
@Override
public int hashCode() {
    return Objects.hash(id, customer, lines);
}
```

putting the entity into a `HashSet` can access associations and initialize proxies/collections. Equality can also cause queries, recursion, or `LazyInitializationException` when the entity is detached.

Design equality around domain-appropriate identity/keys and avoid lazy relationships in `equals/hashCode`.

### JSON/XML Serialization

Serializers may call getters for every property. If a controller returns an entity directly:

```java
return order;
```

the serializer can traverse `customer`, `lines`, and deeper relationships. Consequences can include:

- Many unexpected SELECTs.
- N+1 queries.
- Circular references during serialization.
- `LazyInitializationException` if the context is closed.
- Responses coupled to internal entity structure.

DTOs or projections loaded according to an appropriate fetch plan are usually easier to control.

### Debugger, Mappers, and Validation

An IDE can invoke getters or `toString` when expanding objects. An object mapper can traverse getters to build a DTO. A validator can call `collection.isEmpty()` or `size()`. All of these operations can touch lazy state.

When debugging, correlate the SQL log with the moment you inspect an object. For mappers/validators, check what associations the actual code reads.

## 6. Accessing Nested Associations

An expression:

```java
String city = order
    .getCustomer()
    .getAddress()
    .getCity();
```

can trigger multiple initializations:

1. Load Order if not yet present.
2. Initialize the Customer proxy.
3. Initialize the Address proxy.
4. Read city.

Illustrative SQL:

```sql
SELECT ... FROM orders WHERE id = ?;
SELECT ... FROM customers WHERE id = ?;
SELECT ... FROM addresses WHERE id = ?;
```

If associations were already fetch-joined, included in an EntityGraph, or initialized earlier, fewer than three queries may be emitted. Not every getter call produces a SELECT; queries typically fire the first time an unloaded portion of state is requested.

## 7. Fetch Plans Determine Preloaded Data

Mappings declare the default strategy; queries/use cases can request specific data earlier.

### Fetch Join

```java
List<Order> orders = em.createQuery(
    "select distinct o " +
    "from Order o " +
    "join fetch o.customer " +
    "where o.status = :status",
    Order.class
)
.setParameter("status", OrderStatus.OPEN)
.getResultList();
```

`join fetch` requests loading Customer along with the Order query. When calling `order.getCustomer().getName()` afterward, the association is usually already fetched.

Illustrative SQL:

```sql
SELECT o.*, c.*
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = ?;
```

Collection fetch joins can multiply SQL rows by element count. `distinct` in JPQL expresses unique entity results, but does not mean duplicate rows are eliminated from the physical SQL.

### EntityGraph

A JPA EntityGraph declares the associations to load for a use case:

```java
EntityGraph<Order> graph =
    em.createEntityGraph(Order.class);

graph.addAttributeNodes("customer");

Order order = em.find(
    Order.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

EntityGraph decouples the fetch plan from default mappings. The provider may use joins or separate queries to satisfy the graph; do not assume every graph always becomes a single SELECT.

### Batch Fetching

If you need to access the Customer of many Orders, batch fetching can group multiple proxies needing initialization into a query with multiple IDs.

Hibernate provides the `@BatchSize` annotation in supported versions:

```java
@ManyToOne(fetch = FetchType.LAZY)
@BatchSize(size = 20)
private Customer customer;
```

Batch size is a grouping upper bound, not a guarantee of a single query in all situations. Batch size can be applied to entities or collections per the appropriate mapping/configuration.

### Subselect Fetching

Hibernate can use subselect fetching for certain collections to load collections for a group of parents in one query based on the prior parent query. `@Fetch(FetchMode.SUBSELECT)` is a Hibernate-specific configuration. Measure SQL and memory in real use cases.

## 8. N+1 Queries from Lazy Access in a Loop

Example loading 50 orders:

```java
List<Order> orders = em.createQuery(
    "select o from Order o",
    Order.class
).getResultList();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If each Order references a different Customer and proxies are uninitialized, this can emit:

- One query loading the list of Orders.
- Up to 50 queries loading Customers.

The total can be 51 SELECTs. If multiple Orders share the same Customer, proxies are already initialized in L1, L2 cache hits occur, or batch fetching is active, the actual query count may be lower.

```mermaid
flowchart TD
    Q["SELECT list of 50 Orders"] --> O["50 Orders in memory"]
    O --> A["Access Customer of each Order"]
    A --> B["Can emit multiple separate SELECTs"]
    B --> N["N+1 query"]
```

### How to Address It

- Fetch join the needed associations in the query.
- EntityGraph per use case.
- Batch/subselect fetching when keeping lazy mappings.
- DTO projection if only certain fields are needed.
- Split into a list query and a query for related data by ID set.
- Count queries in integration/performance tests.

Do not change every association to EAGER just to fix N+1. EAGER can load unneeded data, create complex joins, or trigger secondary queries. Use-case-specific fetch plans usually offer better control.

## 9. Lazy Loading After an Entity Is Detached

A lazy proxy/collection needs an active Session or Persistence Context to load uninitialized state.

```java
Order order;

try (EntityManager em = emf.createEntityManager()) {
    order = em.find(Order.class, orderId);
}

// EntityManager is closed.
String name = order.getCustomer().getName();
```

If Customer is still an uninitialized proxy, accessing it after the context closes can throw `LazyInitializationException`.

Similarly, iterating `order.getLines()` after the Session closes can fail if the collection has not been initialized.

### Why Can Scalar Fields Still Be Read?

Fields already loaded into the Java object can still be read after detachment. The issue lies in state Hibernate has not yet loaded and needs a Session to query.

### `merge()` Does Not Reattach the Old Object

```java
Order managed = em.merge(detachedOrder);
```

`merge` copies detached state into a managed instance and returns that instance. The original `detachedOrder` object does not automatically become managed. If you need to access lazy data, work with the returned instance inside an appropriate transaction.

### Initialize Before Closing the Context

Hibernate provides a helper:

```java
Hibernate.initialize(order.getLines());
```

This is a Hibernate-specific API and requires an open Session. It initializes the specified collection; lazy associations inside each OrderLine may still be uninitialized.

If the DTO needs `line.getProduct().getName()`, merely initializing lines does not guarantee Product is loaded. Use fetch join/EntityGraph or map DTOs inside the transaction with a complete fetch plan.

## 10. Checking Whether Proxies and Collections Are Initialized

Use state-checking APIs rather than calling getters just to test.

### Hibernate `isInitialized`

```java
import org.hibernate.Hibernate;

boolean customerLoaded =
    Hibernate.isInitialized(order.getCustomer());

boolean linesLoaded =
    Hibernate.isInitialized(order.getLines());
```

`Hibernate.isInitialized` checks whether a proxy/collection is initialized. This is a Hibernate-specific API.

### JPA `PersistenceUnitUtil.isLoaded`

```java
PersistenceUnitUtil util =
    emf.getPersistenceUnitUtil();

boolean customerLoaded =
    util.isLoaded(order, "customer");
```

`isLoaded(entity, attributeName)` checks the attribute's load state according to JPA.

### Checking Enhanced Lazy Attributes

For bytecode-enhanced entities, Hibernate provides property-level APIs such as:

```java
boolean contentLoaded =
    Hibernate.isPropertyInitialized(document, "content");
```

The property name must match the mapping, and support depends on the Hibernate version.

| API | Scope | Portability |
| --- | --- | --- |
| `Hibernate.isInitialized(value)` | Hibernate proxy/collection | Hibernate-specific |
| `Hibernate.isPropertyInitialized(entity, name)` | Lazy attribute of an enhanced entity | Hibernate-specific |
| `PersistenceUnitUtil.isLoaded(entity, name)` | Entity attribute per JPA | Jakarta Persistence |
| `em.contains(entity)` | Whether the entity is managed in the context | JPA |

`em.contains(entity)` does **not** indicate whether associations are initialized. A managed entity can still hold lazy proxies or collections.

## 11. L1, L2 Cache and Actual Query Count

When a proxy needs initialization, Hibernate may retrieve state from L1, L2, or the database depending on cache mapping/policy.

- **L1 / Persistence Context:** if the entity is already in the context, the provider can reuse the same managed instance and avoid re-querying.
- **L2:** can supply entity/collection state if caching is configured and the entry matches.
- **Database:** queried when caches lack suitable data or policy requires it.

Therefore, not every proxy initialization guarantees a database SELECT. Still, access has costs for state restoration and cache handling.

```java
Customer customer = order.getCustomer();

String first = customer.getName();  // May initialize.
String second = customer.getName(); // Usually no second SELECT.
```

After the first time, the proxy is initialized in the Persistence Context. Subsequent calls use the held state.

When checking for N+1, distinguish between warm and cold caches and run in a fresh Persistence Context so L1 does not mask query behavior. L2 cache should also be controlled in integration tests.

## 12. DTO Mapping and JSON Serialization

A service can look simple:

```java
@Transactional(readOnly = true)
public List<OrderResponse> listOrders() {
    return em.createQuery(
        "select o from Order o",
        Order.class
    ).getResultList()
     .stream()
     .map(OrderResponse::from)
     .toList();
}
```

If `OrderResponse.from` reads Customer and lines, DTO mapping can trigger many queries. If the mapper runs outside the transaction after the Session closes, it can throw LazyInitializationException.

### Projection for List Screens

```java
public record OrderSummary(
    Long orderId,
    String orderNumber,
    String customerName
) {}
```

```java
List<OrderSummary> summaries = em.createQuery(
    "select new com.example.OrderSummary(" +
    "o.id, o.orderNumber, c.name) " +
    "from Order o join o.customer c",
    OrderSummary.class
).getResultList();
```

A projection retrieves only the fields needed for the screen and avoids traversing proxies afterward.

### Entity Responses Should Not Let the Serializer Decide the Fetch Plan

If a controller returns entities directly, the serializer can call every getter, initialize deep associations, and generate N+1. DTOs define the returned data, yet the query still has to load the data the DTO needs.

## 13. Open Session in View Does Not Make Lazy Loading Free

Open EntityManager in View (OSIV) can keep the Persistence Context open through most of the HTTP request lifecycle. When a controller or serializer accesses a lazy association, Hibernate can still query.

Trade-offs:

- SQL can be emitted in the web/serialization layer, outside service boundaries.
- N+1 is easily masked.
- Query timing is hard to predict.
- Persistence Contexts may live longer than necessary.
- Database errors can appear late while building the response.

OSIV can reduce some LazyInitializationExceptions, but does not replace fetch planning. If OSIV is off, build complete DTOs inside the service transaction. If OSIV is on, still control queries and do not let serializers dictate an accidental fetch plan.

## 14. Field Access, Property Access, and Proxies

JPA can use field access or property access depending on annotation placement/access strategy.

### Field Access

```java
@Entity
@Access(AccessType.FIELD)
public class Order {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    public Customer getCustomer() {
        return customer;
    }
}
```

The provider manages fields and may use proxies/bytecode enhancement per mapping. When the application calls the getter, it reads the field value; if the field holds a proxy, further access on the proxy can initialize the related entity.

### Property Access

```java
@Entity
@Access(AccessType.PROPERTY)
public class Order {

    private Long id;
    private Customer customer;

    @Id
    public Long getId() {
        return id;
    }

    @ManyToOne(fetch = FetchType.LAZY)
    public Customer getCustomer() {
        return customer;
    }
}
```

In property access, the provider calls getters/setters per the mapping. Avoid placing heavy business logic or repository queries inside persistent property getters; that makes SQL timing unpredictable and can cause recursion.

### Final Classes and Final Methods

Traditional subclass proxies have limitations with final classes or final methods because they cannot override to intercept. Bytecode enhancement uses a different mechanism, yet still requires appropriate configuration. Check proxy/enhancement requirements for your specific Hibernate version and mapping.

A proxy may have a runtime class different from the original entity. Do not use simple `getClass()` to infer the persistent type in all cases.

## 15. Mappings That Can Load Earlier Than Expected

Declaring `fetch = LAZY` does not guarantee the provider always defers the association in every situation.

An association may already be loaded because:

- The query uses `JOIN FETCH`.
- An EntityGraph requests the association.
- The mapping or provider chooses to fetch to satisfy semantics.
- The association was initialized earlier in the same Persistence Context.
- L2 cache supplies the data and the provider needs no new SELECT.
- An earlier query already loaded the same entity/association.
- Some relationships default to EAGER if not declared explicitly.

Per Jakarta Persistence, `@ManyToOne` and `@OneToOne` default to EAGER; `@OneToMany` and `@ManyToMany` default to LAZY. For code requiring query control, declaring fetch explicitly helps readers understand intent. LAZY still depends on provider/mapping for some associations.

### One-to-One and Optional Associations

`@OneToOne(fetch = LAZY)` can be difficult to keep lazy on the inverse (`mappedBy`) side, because the current table lacks an FK to know whether a related row exists. Hibernate may need enhancement or a query to determine the association.

With optional associations or inheritance, the provider sometimes needs extra information to determine the related entity/concrete subtype. Do not assume every one-to-one behaves like a simple many-to-one proxy.

## 16. Avoiding Data Loading from Helpers and Mappers

Common sources causing unexpected queries:

| Access source | Why it can trigger loading |
| --- | --- |
| Logging entire entities | Calls `toString()` and reads associations |
| Lombok/IDE-generated equality | Traverses lazy fields/collections |
| DTO mappers | Calls getters of associations |
| JSON/XML serializers | Traverses all properties |
| Validators | Calls `size()`, `isEmpty()`, or reads relationships |
| Template engines | Calls getters while rendering |
| Debugger | Automatically evaluates getters/toString |
| Collection copying | Iterates the entire wrapper |

Instead of logging the entire entity:

```java
log.debug("Processing order id={}", order.getId());
```

If more information is needed, construct a summary/DTO with a clear fetch plan.

## 17. Measuring Access Timing with SQL Logging

In development environments, SQL logging can be enabled. With Spring Boot and Hibernate 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Experiment:

```java
Order order = em.find(Order.class, orderId);
System.out.println("Order loaded");

Customer customer = order.getCustomer();
System.out.println("Customer reference obtained");

String name = customer.getName();
System.out.println("Customer name loaded");
```

Observe the logs to identify at which step the Customer SELECT appears. Check proxy state:

```java
System.out.println(
    Hibernate.isInitialized(order.getCustomer())
);

Customer customer = order.getCustomer();

System.out.println(Hibernate.isInitialized(customer));

String name = customer.getName();

System.out.println(Hibernate.isInitialized(customer));
```

Results depend on fetch plan/cache. SQL logs and initialized state help avoid guessing from getters.

Bind logging at TRACE can record IDs, emails, or business data. Enable it only in safe environments, mask sensitive values, and disable it after diagnosis.

## 18. Counting Queries to Detect N+1

Query counts can be observed using:

- Hibernate Statistics.
- JDBC/DataSource proxies such as datasource-proxy or P6Spy.
- Integration tests with instrumentation.
- APM/tracing to correlate SQL with requests.

Hibernate Statistics example:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();
stats.clear();

orderService.listOrderSummaries();

long statements = stats.getPrepareStatementCount();
```

Statistics are scoped to the SessionFactory and can be altered by concurrent requests. Do not reset global statistics in production to measure one request without isolation. In sequential integration tests, it is more useful.

Run tests with both cold and warm caches. L1/L2 can reduce query counts on subsequent runs and hide N+1.

## 19. Choosing a Fetch Plan Based on Use-Case Needs

| Need | Typically appropriate approach |
| --- | --- |
| Only Order ID and number | DTO/scalar projection |
| Order and Customer | Fetch join or EntityGraph |
| List of Orders with Customer | To-one fetch join or EntityGraph |
| Collection of one parent | Fetch join/EntityGraph or initialize in transaction |
| Collections of multiple parents | Batch/subselect or separate query by parent IDs |
| Large BLOB/CLOB on demand | Lazy basic attribute with enhancement or separate query |
| Multiple screens with different needs | Dedicated fetch plan per use case |
| Large reports | Projection/streaming/batch query; avoid large entity graphs |

### To-One and To-Many Have Different Risks

To-one fetch joins generally do not multiply root rows the way collection fetch joins do. Fetch joining two collections can cause Cartesian multiplication. For example, an Order with 10 lines and 5 payments can generate 50 SQL rows for a single Order.

Pagination with collection fetch joins also requires caution; providers may have to apply limits in memory or emit warnings depending on the Hibernate version. One pattern is to paginate root IDs first, then load associations for that page's ID set.

## 20. Process for Finding Which Attribute Triggers Data Loading

When a request emits unexpectedly many SQL statements:

1. Identify the initial query and loaded entity.
2. Read the mapping of associations/basic attributes: fetch type, ownership, enhancement, batch/subselect.
3. Enable SQL logging in a test environment.
4. Mark access points: getters, iterators, size, toString, equals/hashCode, mappers, serializers, and validators.
5. Check initialized state before/after using Hibernate/JPA APIs.
6. Re-run in a fresh Persistence Context to isolate L1/L2 effects.
7. Count queries in integration tests to reproduce N+1.
8. Design a fetch plan: fetch join, EntityGraph, batch/subselect, or projection.
9. Re-measure query count, row count, duration, and memory.
10. Check detached boundaries so mappers/serializers do not access lazy data after the Session closes.

Do not mass-convert LAZY to EAGER before knowing which attribute triggers queries and what data the use case needs.

## 21. Combined Example: Order Summary and Order Detail

The list screen only needs ID, order number, and customer name. Use a projection:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    String customerName
) {}
```

```java
List<OrderSummary> summaries = em.createQuery(
    "select new com.example.OrderSummary(" +
    "o.id, o.orderNumber, c.name) " +
    "from Order o join o.customer c " +
    "where o.status = :status",
    OrderSummary.class
)
.setParameter("status", OrderStatus.OPEN)
.getResultList();
```

The detail page also needs order lines:

```java
Order detail = em.createQuery(
    "select distinct o from Order o " +
    "join fetch o.customer " +
    "left join fetch o.lines " +
    "where o.id = :id",
    Order.class
)
.setParameter("id", orderId)
.getSingleResult();
```

If each line also needs Product, the query can add a to-one fetch join on Product or use an appropriate EntityGraph. Choosing data per screen helps avoid loading a large graph on every request.

## 22. Common Mistakes

### Mistake 1: Assuming calling an association getter has loaded the entity

`order.getCustomer()` may only return a proxy.

**Resolution:** check `Hibernate.isInitialized` or read a property requiring state inside an open Session and observe the SQL.

### Mistake 2: Assuming a collection getter always runs a SELECT

The getter may only return a wrapper; iterating or requesting elements typically triggers initialization.

**Resolution:** distinguish obtaining a reference from initializing a collection.

### Mistake 3: Accessing the ID and concluding the proxy is initialized

The identifier may already be known from the FK.

**Resolution:** check state using APIs; do not use the ID getter as a test.

### Mistake 4: Assuming `FetchType.LAZY` is guaranteed on every field

Lazy basic attributes typically require enhancement; some LAZY associations depend on the provider.

**Resolution:** verify enhancement, mapping, and actual SQL.

### Mistake 5: Calling size and assuming it only runs COUNT

Standard lazy collections may load the collection; extra-lazy only optimizes certain operations.

**Resolution:** inspect SQL or use an explicit COUNT query if only the count is needed.

### Mistake 6: toString initializes associations

Loggers can call toString and iterate collections.

**Resolution:** exclude associations from toString; log only IDs/scalars.

### Mistake 7: equals/hashCode touches lazy relations

Equality can cause SQL, recursion, or detached errors.

**Resolution:** define identity fields; do not include associations in equality.

### Mistake 8: Serializing entities directly

Serializers can call all getters, causing N+1 or LazyInitializationException.

**Resolution:** return DTOs/projections per the fetch plan.

### Mistake 9: Treating OSIV as a root-cause fix

OSIV can move SQL to the web layer and mask N+1.

**Resolution:** design clear service transactions and fetch plans.

### Mistake 10: Initializing collections inside a loop

`Hibernate.initialize` per parent can create N+1.

**Resolution:** appropriate fetch joins, batch/subselect, or querying by ID set.

### Mistake 11: Initializing a collection but forgetting inner associations

Initializing lines does not necessarily load each line's Product.

**Resolution:** the fetch plan must include the associations the DTO actually needs.

### Mistake 12: Using detached entities and accessing lazy fields

Uninitialized proxies no longer have a Session to load.

**Resolution:** load/map inside the transaction or re-query a managed instance.

### Mistake 13: Merging and then reading the original detached object

`merge` returns a different managed instance.

**Resolution:** use the object returned by merge.

### Mistake 14: Concluding every getter causes a query

Initialized proxies or caches can avoid new SELECTs.

**Resolution:** measure first-time initialization and cache state.

### Mistake 15: Fetch joining every collection

Can cause Cartesian multiplication, duplicate data, and pagination issues.

**Resolution:** choose a minimal fetch plan, possibly splitting queries.

### Mistake 16: The debugger makes SQL appear

The IDE can auto-evaluate getters/toString.

**Resolution:** control auto-evaluation and correlate SQL logs with executed code.

## 23. Self-Check Questions

**1. Does calling `order.getCustomer()` guarantee a Customer SELECT is emitted?**

No. Hibernate may only return an uninitialized proxy. Accessing state such as `getName()` typically triggers loading.

**2. Why might calling `customer.getId()` not initialize the proxy?**

The identifier is usually already known from the foreign key and stored in the proxy; reading the ID may not require loading entity state.

**3. Does calling `order.getLines()` necessarily load all OrderLines?**

No. The getter may return a collection wrapper; iterating or requesting element data typically triggers initialization.

**4. Does `collection.size()` always run a SQL COUNT?**

No. Standard lazy collections may load the collection; extra-lazy can optimize certain operations depending on the provider.

**5. Why might `@Basic(fetch = LAZY)` not defer loading a LOB?**

LAZY for basic attributes is a hint; Hibernate typically requires bytecode enhancement and proper configuration to load attributes separately.

**6. Does `Hibernate.initialize(collection)` load lazy associations inside each element?**

Not necessarily. It initializes the specified collection; inner associations may remain lazy.

**7. Why can accessing a lazy property after the EntityManager closes fail?**

The provider needs a Session/Persistence Context to query uninitialized state.

**8. Does `em.contains(entity)` prove all associations are loaded?**

No. It only checks whether the entity is managed in the context; associations may still be lazy.

**9. How do N+1 queries occur?**

One query loads N parents, then code accesses a lazy association of each parent, emitting up to N or more additional queries.

**10. Why can toString/equals/hashCode cause SQL?**

If they read associations or iterate lazy collections, Hibernate must initialize the data.

**11. What role do fetch join and EntityGraph play?**

They describe related data to load for a use case, avoiding scattered lazy queries and controlling N+1.

**12. Is OSIV the optimal solution for lazy loading?**

No. It can keep the Session open into the web layer, but also shifts SQL into serialization/views and masks N+1. Fetch plans and DTOs still need design.

**13. Which object does `merge(detached)` return?**

A managed instance holding the merged state; the detached object passed in does not itself become managed.

**14. How do you identify which access triggers a SELECT?**

Enable SQL logging, check initialized state before/after, and correlate getters/iterators/mappers/serializers with when SQL appears.

## 24. Key Takeaways

- **Obtaining a reference does not mean loading state:** an association getter may only return a proxy or collection wrapper.
- **Entity proxies typically initialize when the application needs actual attributes**; the identifier may be readable without loading the whole entity.
- **Lazy collections typically initialize when elements are needed**, such as iterating or calling methods needing data.
- **Lazy basic attributes typically require bytecode enhancement**; do not rely solely on `@Basic(fetch = LAZY)`.
- **`toString`, `equals`, `hashCode`, mappers, serializers, validators, and debuggers** can inadvertently touch lazy state.
- **Detached uninitialized proxies/collections cannot load themselves** without an appropriate Session.
- **`Hibernate.initialize` is a Hibernate-specific API** and does not automatically load all nested associations.
- **L1/L2 caches affect SQL counts**, so the first access in a fresh context can differ from later ones.
- **N+1 is a common consequence of lazy access in loops**; fetch join, EntityGraph, batch/subselect, and DTO projections help control it.
- **SQL logs and initialized state are better evidence than guessing from getters**; designing fetch plans per use case makes query timing clear.

Lazy loading pays off when the application only loads data it actually needs. To use it safely, recognize **the moment a lazy reference transitions into initialized data**, control code that inadvertently accesses attributes, and prepare fetch plans before leaving the transaction. Queries then become intentional, avoiding N+1 and reducing both redundant data and lazy initialization errors.
