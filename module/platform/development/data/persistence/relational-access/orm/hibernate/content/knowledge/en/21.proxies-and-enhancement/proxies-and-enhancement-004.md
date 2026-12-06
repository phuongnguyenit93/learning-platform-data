# Identifying Load State and Intentional Initialization in Hibernate

When Hibernate returns an entity, not every association, collection, or lazy attribute has necessarily been loaded from the database. An object can be **managed** in the persistence context while still holding uninitialized proxies or unloaded collections. Therefore, when you need to know which data is ready and when to load missing parts, the application must distinguish three states:

- **Managed:** the entity belongs to the persistence context and is tracked by Hibernate.
- **Loaded/initialized:** the entity, proxy, collection, or specific attribute already holds the needed data in memory.
- **Detached:** the object is no longer managed by the persistence context; unloaded lazy parts may no longer be able to load.

This lesson explains how to **identify load state** using JPA and Hibernate, how to **intentionally initialize** using the right APIs, and how to choose a fetch plan so data is loaded where needed. The content applies to Hibernate ORM 6.x and Jakarta Persistence. Some state-checking APIs are Hibernate-specific; if you need code portable across JPA providers, prefer standard APIs.

## 1. Why Identify Load State?

Suppose an order has a customer and multiple order items:

~~~java
PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, 42L);

Customer customer = order.getCustomer();
List<OrderItem> items = order.getItems();
~~~

If the associations are mapped LAZY, when `find` completes:

- `order` may be a loaded managed entity.
- `customer` may be an uninitialized proxy/reference.
- `items` may be a persistent collection wrapper that has not loaded its contents.
- Some basic attributes may also remain unloaded if using lazy attribute loading with bytecode enhancement.

Having a Java reference does not prove the target data has been read from the DB. If code calls `customer.getName()` or loops through `items`, Hibernate may emit SQL to initialize the corresponding part.

~~~mermaid
flowchart TD
    A["Entity is loaded"] --> B["Managed entity"]
    B --> C["To-one association"]
    B --> D["Collection"]
    B --> E["Basic lazy attribute"]
    C --> F["Proxy/reference may be uninitialized"]
    D --> G["PersistentCollection may be uninitialized"]
    E --> H["Field may not be loaded"]
    F --> I["Check state"]
    G --> I
    H --> I
    I --> J["Choose fetch plan or initialize"]
~~~

Identifying state is useful when:

- Preparing to serialize data or build a DTO without wanting to inadvertently emit extra SQL.
- Debugging N+1 queries and pinpointing which association is initialized inside a loop.
- Processing an entity before closing a transaction/session.
- Writing logging, audit, or mappers that must not arbitrarily access lazy state.
- Optimizing a use case that only needs part of an object graph.

**Managed does not mean fully loaded.** An entity can be managed while its lazy associations remain uninitialized.

## 2. How Do Proxies, Persistent Collections, and Lazy Attributes Differ?

### 2.1. Proxies for To-One Associations

For `@ManyToOne(fetch = LAZY)` or certain `@OneToOne` mappings, Hibernate can return a proxy representing the target entity. The proxy holds the identifier and can defer reading other attributes until needed.

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

After loading `PurchaseOrder`, `getCustomer()` can return a reference without reading the corresponding `customers` row yet. Accessing the ID usually does not require initializing the proxy because the ID is known from the foreign key; accessing `getName()` usually requires loading the target.

Do not use `customer == null` to conclude a proxy is initialized. An uninitialized proxy is still a non-null object. If the FK is null, the association can genuinely be null; that is a different state.

### 2.2. Persistent Collections for To-Many

For `@OneToMany` or `@ManyToMany`, Hibernate typically uses a collection wrapper such as `PersistentBag`, `PersistentSet`, or a corresponding implementation. The wrapper can exist in Java before elements are loaded.

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderItem> items = new ArrayList<>();
~~~

`order.getItems()` may return an uninitialized wrapper. Operations such as `size()`, `iterator()`, `contains()`, or accessing elements can trigger collection loading, depending on the operation, extra-lazy behavior, and mapping. Do not assume every method on a collection has the same SQL cost.

### 2.3. Lazy Basic Attributes with Bytecode Enhancement

A scalar attribute can also be lazy-loaded when supported by mapping and enhancement:

~~~java
@Basic(fetch = FetchType.LAZY)
@Lob
private String longDescription;
~~~

For basic attributes, Hibernate typically needs bytecode enhancement to intercept field access and load the corresponding lazy group. This mechanism differs from entity proxies and from persistent collections. Therefore, checking that an entity proxy is initialized is not enough to conclude all basic lazy attributes are loaded.

## 3. Checking State with Portable JPA APIs

If you want code less coupled to Hibernate, use `PersistenceUnitUtil` from `EntityManagerFactory`.

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceUnitUtil;

public class LoadStateInspector {
    private final PersistenceUnitUtil persistenceUtil;

    public LoadStateInspector(EntityManagerFactory emf) {
        this.persistenceUtil = emf.getPersistenceUnitUtil();
    }

    public boolean isCustomerLoaded(PurchaseOrder order) {
        return persistenceUtil.isLoaded(order, "customer");
    }

    public boolean isOrderLoaded(PurchaseOrder order) {
        return persistenceUtil.isLoaded(order);
    }
}
~~~

Or obtain the utility directly:

~~~java
PersistenceUnitUtil util =
        entityManagerFactory.getPersistenceUnitUtil();

boolean entityLoaded = util.isLoaded(order);
boolean customerLoaded = util.isLoaded(order, "customer");
boolean itemsLoaded = util.isLoaded(order, "items");
~~~

### 3.1. `isLoaded(entity)`

`isLoaded(entity)` checks the entity's loaded state per the JPA contract. Interpretation must align with attributes required to be eager by the mapping and fetch plan. It is not a command saying "ensure every association across the entire object graph is loaded."

An entity can be considered loaded while LAZY associations remain uninitialized. Thus, if the goal is to check `customer` or `items`, use the overload taking the attribute name.

### 3.2. `isLoaded(entity, attributeName)`

The attribute overload reports the loaded state of a specific attribute per JPA semantics:

~~~java
if (util.isLoaded(order, "customer")) {
    // Attribute customer is loaded per JPA state.
} else {
    // Not loaded; do not access the getter just to check.
}
~~~

The attribute name is **the Java field/property name in the mapping**, not the SQL column name. For example, use `"customer"` rather than `"customer_id"`.

Checking state should not cause an association to initialize merely to inspect whether it has initialized. This is why you should use inspection APIs rather than calling getters and inferring from the returned object.

### 3.3. `PersistenceUtil`

Jakarta Persistence also has `Persistence.getPersistenceUtil()` to obtain a shared load-state checking utility:

~~~java
import jakarta.persistence.Persistence;
import jakarta.persistence.PersistenceUtil;

PersistenceUtil util = Persistence.getPersistenceUtil();
boolean loaded = util.isLoaded(order, "items");
~~~

`PersistenceUnitUtil` comes from a specific factory; `PersistenceUtil` is a general standard utility. When an application has multiple persistence units or providers, use the right factory/persistence unit to avoid checking against the wrong context.

### 3.4. Portable APIs Do Not Expose All Internal Details

JPA focuses on whether an attribute/entity is loaded per the contract. It does not expose full details on proxy implementations, collection wrappers, dirty trackers, or internal lazy groups. If you need those details for Hibernate debugging, you can use Hibernate APIs.

## 4. Checking State with Hibernate APIs

Hibernate provides the `org.hibernate.Hibernate` utility class. Commonly used methods in Hibernate 6.x include `isInitialized`, `initialize`, `isPropertyInitialized`, and `unproxy`.

~~~java
import org.hibernate.Hibernate;
~~~

### 4.1. `Hibernate.isInitialized(Object)`

This method checks whether a proxy or persistent collection has been initialized:

~~~java
boolean customerInitialized =
        Hibernate.isInitialized(order.getCustomer());

boolean itemsInitialized =
        Hibernate.isInitialized(order.getItems());
~~~

How to read the result:

- `false`: the proxy/collection is still uninitialized.
- `true`: the proxy/collection is initialized or the object does not require initialization via that mechanism.

This is a Hibernate-specific API, useful when code is known to run on Hibernate. For to-one associations, pass the proxy/reference; for to-many, pass the persistent collection wrapper.

Do not call `Hibernate.initialize()` before `isInitialized()` if the goal is solely to check. `initialize()` can emit SQL and change the load state.

### 4.2. `Hibernate.isPropertyInitialized(entity, propertyName)`

For enhanced lazy attributes, check the specific attribute:

~~~java
boolean descriptionLoaded =
        Hibernate.isPropertyInitialized(product, "longDescription");
~~~

This method checks whether a property has been initialized per Hibernate's mechanism. It is especially useful when using bytecode-enhanced lazy attribute loading, where the entity object itself may be loaded while a basic field remains unloaded.

The property name is the entity attribute name. This is a Hibernate-specific API; if code must run across other providers, prefer `PersistenceUnitUtil.isLoaded(entity, attributeName)` and verify provider support for the mapping.

### 4.3. Checking Managed State Differs from Loaded State

Hibernate/JPA also has an API to check whether an entity belongs to the persistence context:

~~~java
boolean managed = entityManager.contains(order);
~~~

`contains()` answers whether the entity is managed in the current EntityManager, not whether associations are loaded.

| Question | Appropriate API |
| --- | --- |
| Is the entity managed in this EntityManager? | `EntityManager.contains(entity)` |
| Is the entity/attribute loaded per JPA? | `PersistenceUnitUtil.isLoaded(...)` |
| Is the Hibernate proxy/collection initialized? | `Hibernate.isInitialized(...)` |
| Is a specific lazy property initialized? | `Hibernate.isPropertyInitialized(...)` |

A detached entity can still be a Java object with all fields loaded; `contains()` returns false yet the data is available. Conversely, a managed entity can have uninitialized proxies/collections.

## 5. Intentional Initialization with `Hibernate.initialize()`

If code genuinely needs a proxy or collection before the Session closes, Hibernate provides:

~~~java
Hibernate.initialize(order.getCustomer());
Hibernate.initialize(order.getItems());
~~~

`initialize()` asks Hibernate to initialize the proxy or persistent collection if not yet initialized. If the object is already initialized, the operation typically does not reload.

### 5.1. Initializing Inside an Open Transaction

~~~java
@Transactional(readOnly = true)
public OrderDetails loadDetails(long orderId) {
    PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new OrderNotFoundException(orderId);
    }

    Hibernate.initialize(order.getCustomer());
    Hibernate.initialize(order.getItems());

    return OrderDetails.from(order);
}
~~~

`OrderDetails`, `OrderNotFoundException`, and `from()` are illustrative domain/API components. Spring/JPA/Hibernate imports should be added per the application.

Key point: **initialization must happen while the persistence context is active**. If the proxy is uninitialized and the Session has closed, Hibernate no longer has an appropriate context/connection to load data and can throw `LazyInitializationException`.

### 5.2. `initialize()` Does Not Recursively Load the Entire Graph

Suppose `order` has `items`, and each item has a LAZY `product`. Calling:

~~~java
Hibernate.initialize(order.getItems());
~~~

only guarantees the `items` collection is initialized. It **does not guarantee** that every `item.getProduct()`, `product.getCategory()`, or nested association is loaded. If code later accesses nested relationships, they can still emit SQL or fail after the Session closes.

Check every needed attribute and design a fetch plan for the desired graph. Do not treat a single initialize call as loading the whole entity tree.

### 5.3. Collections Can Be Very Large

`Hibernate.initialize(order.getItems())` loads the entire collection per the mapping. If an order has hundreds of thousands of items, this can be expensive in memory/DB. Before initializing, ask:

- Does the use case really need all elements?
- Can a paginated/projection query be used instead of a collection?
- Can filtering be done in the DB?
- Is the collection appropriately batch-fetched or cached?

Intentional initialization means **loading only the data the caller genuinely needs**, not initializing everything out of convenience.

## 6. Unproxy and Accessing the Real Entity Class

For to-one proxies, code sometimes needs the real target entity rather than the proxy wrapper. Hibernate provides:

~~~java
Customer customer =
        Hibernate.unproxy(order.getCustomer(), Customer.class);
~~~

`unproxy()` returns the unproxied object; if the proxy is uninitialized, the operation may need to initialize it and emit SQL. If the target does not exist or the proxy type is incompatible, an exception may occur.

Do not call `unproxy()` merely to log the class name or compare objects. If you only need to check whether it is initialized, use `Hibernate.isInitialized()`. If you only need the ID, read the identifier via mapping/proxy appropriately without loading the entire target.

### 6.1. Proxy Class Does Not Necessarily Equal Entity Class

With subclass proxies, `object.getClass()` can return the proxy class rather than the real entity class. Do not use direct class comparison as a way to detect loaded state. If the real type is needed, use the appropriate Hibernate API and understand that some ways of obtaining the real class can initialize the proxy.

### 6.2. `unproxy()` Does Not Replace a Fetch Plan

If an API needs customer name, it is better to query a DTO or fetch join customer upfront. Unproxy is an operation on an existing object graph, not a general strategy for optimizing SQL counts.

## 7. Initializing via Fetch Join or EntityGraph

If the needed data is known ahead of time, define the fetch plan in the query. This is usually cleaner than loading the root and scattering `Hibernate.initialize()` calls.

### 7.1. Fetch Join

~~~java
PurchaseOrder order = entityManager.createQuery(
        "select o from PurchaseOrder o " +
        "join fetch o.customer " +
        "left join fetch o.items " +
        "where o.id = :id",
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .getSingleResult();
~~~

One query can retrieve customer and items with order. However, collection fetch joins cause the result set to have repeated root rows; do not arbitrarily combine multiple large collections or pagination.

### 7.2. EntityGraph

~~~java
@Entity
@NamedEntityGraph(
    name = "PurchaseOrder.details",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode("items")
    }
)
public class PurchaseOrder {
    // Remaining fields and mappings.
}
~~~

Using the graph:

~~~java
EntityGraph<?> graph =
        entityManager.getEntityGraph("PurchaseOrder.details");

PurchaseOrder order = entityManager.find(
        PurchaseOrder.class,
        orderId,
        Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

EntityGraph describes the attributes to fetch per use case. The provider may use JOIN or SELECT; a graph does not force a single SQL statement. If the graph has large collections, still inspect the result set and query plan.

### 7.3. DTO Projection

If the caller only needs customer name and line item count, query a DTO:

~~~java
public record OrderSummary(
        Long orderId,
        String customerName,
        Long itemCount
) {}
~~~

~~~java
List<OrderSummary> summaries = entityManager.createQuery(
        "select new com.example.api.OrderSummary(" +
        "o.id, c.name, count(i)) " +
        "from PurchaseOrder o " +
        "join o.customer c " +
        "left join o.items i " +
        "group by o.id, c.name",
        OrderSummary.class
    )
    .getResultList();
~~~

`com.example.api.OrderSummary` is an illustrative package. Projections avoid creating a large managed entity graph when only read data is needed. They also avoid relying on lazy initialization after the transaction ends.

## 8. Identifying State in Mappers, Serializers, and Logging

A mapper can inadvertently trigger lazy loading:

~~~java
public OrderDto toDto(PurchaseOrder order) {
    return new OrderDto(
        order.getId(),
        order.getCustomer().getName(),
        order.getItems().size()
    );
}
~~~

This code reads customer name and items size. If the associations are uninitialized, the mapper can emit SQL. If the Session is closed, it can fail. If the mapper runs in a loop over many orders, it can create N+1.

### 8.1. Check Before Accessing

With Hibernate:

~~~java
boolean customerLoaded =
        Hibernate.isInitialized(order.getCustomer());

boolean itemsLoaded =
        Hibernate.isInitialized(order.getItems());

if (!customerLoaded || !itemsLoaded) {
    throw new IllegalStateException(
        "Order graph was not fetched for this mapping"
    );
}
~~~

This is a fail-fast approach inside a mapper if the contract requires the graph to be pre-fetched. Do not automatically initialize inside shared mappers, as it hides generated queries and gives the same mapper unpredictable DB costs.

With portable JPA:

~~~java
PersistenceUnitUtil util =
        entityManagerFactory.getPersistenceUnitUtil();

if (!util.isLoaded(order, "customer")
        || !util.isLoaded(order, "items")) {
    throw new IllegalStateException("Required data is not loaded");
}
~~~

Checking is only practical when the mapper has access to the utility and exact attribute names. You can design dedicated DTO queries so runtime checks are unnecessary at every call site.

### 8.2. Do Not Call Getters to "Test Whether Loaded"

The following can initialize the proxy itself:

~~~java
Object customer = order.getCustomer();
String name = order.getCustomer().getName();
~~~

The first line only gets the reference; the second can load the target. If the goal is merely observation, use `isLoaded`/`isInitialized` APIs rather than calling real property getters to check.

### 8.3. JSON Serialization Can Trigger Unexpected Loads

If returning an entity directly over REST, the serializer can invoke getters on associations and inadvertently trigger lazy loading. Consequences include N+1, infinite reference loops, oversized payloads, or `LazyInitializationException`.

A better approach:

1. Define the JSON contract with a DTO.
2. Query/fetch the data the DTO needs inside the transaction.
3. Return the DTO after the transaction finishes.
4. Do not let the serializer arbitrarily traverse the entity graph.

## 9. Load State and Session Lifecycle

### 9.1. Managed Entities, Detached Entities, and Initialized Proxies

| Condition | `EntityManager.contains(entity)` | Can lazy associations load further? |
| --- | --- | --- |
| Managed, association uninitialized | true | Yes, while context is active |
| Managed, association initialized | true | Association data is present; nested associations may still be lazy |
| Detached, association initialized | false | Loaded data can still be read from the object |
| Detached, association uninitialized | false | Usually cannot load; may throw `LazyInitializationException` |
| New/transient entity | false | No managing persistence context to load associations |

A detached entity does not automatically become managed when calling getters. Being able to read loaded fields does not mean Hibernate still tracks changes.

### 9.2. Checking After the Session Closes

State can be checked with Hibernate APIs even after the Session closes:

~~~java
boolean initialized =
        Hibernate.isInitialized(detachedOrder.getItems());
~~~

If the result is false, do not call `Hibernate.initialize()` outside the Session expecting it to open a connection by itself. Open a new transaction/context, reload the entity with a fetch plan, or fetch a fresh DTO.

### 9.3. Do Not Keep a Session Open Just to Avoid Lazy Errors

Open Session in View can keep the persistence context open through the response rendering phase, yet it also allows SQL outside the intended service transaction and easily causes N+1. It should not be seen as a substitute for fetch plans. Defining needed data within the transaction/use case is usually easier to control.

## 10. Intentional Initialization in Specific Scenarios

### Scenario A — Building a DTO Needing a To-One

If only customer name is needed, use fetch join or a DTO query. `Hibernate.initialize(order.getCustomer())` may fit in a small service when the entity is already loaded and the caller truly needs the target, though a query plan is usually clearer.

### Scenario B — Export Needing an Entire Collection

If the collection is moderate in size and business rules truly require all of it, initialize within the transaction and map to DTO. If very large, use a separate paginated/streaming query or batch processing; do not load a huge collection just to serialize.

### Scenario C — Shared Mapper Must Not Emit SQL

Check `Hibernate.isInitialized()` or JPA `isLoaded()` before reading associations. If the graph is insufficient, fail-fast or call a query service with a clear fetch plan. Do not let the mapper decide queries itself.

### Scenario D — Debugging N+1

Log state before and after the loop, combined with Hibernate SQL logging/statistics. Example:

~~~java
log.debug("items initialized before mapping: {}",
        Hibernate.isInitialized(order.getItems()));
~~~

Do not directly log `order.getItems()` via `toString()` if the implementation can iterate the collection and trigger loading.

### Scenario E — Detached Entities from Caches/Application Layer

Do not store entities with uninitialized proxies in an application cache expecting the old Session to survive. Cache DTOs or immutable read models; if an entity is needed, reload it via a fresh persistence context with a specific fetch plan.

## 11. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `contains(entity)` true, yet association getter emits SQL | Managed does not mean all associations are loaded | Use `isLoaded`/`isInitialized` and fetch plans |
| `getAssociation() != null`, yet no target data | Uninitialized proxy is still non-null | Use `Hibernate.isInitialized()` |
| `isLoaded(entity)` true, yet collection still lazy | Entity-level loaded does not mean whole graph loaded | Check specific attributes |
| `Hibernate.initialize()` fails after Session closes | No persistence context remaining to load | Initialize inside transaction or reload |
| Initializing a collection causes memory spike | All elements loaded | Pagination/projection/separate query |
| Collection initialized, yet nested associations still lazy | `initialize()` is not recursive across the graph | Fetch specific graph or initialize needed attributes |
| DTO mapper causes N+1 | Getters in mapper access proxies per entity | Fetch join, batch, or DTO query |
| JSON serialization causes LazyInitializationException | Serializer accesses lazy state outside Session | Return DTO |
| `getClass()` returns proxy class | Proxy subclass / bytecode enhancement | Use appropriate Hibernate API if real type needed |
| Basic lazy field loaded unexpectedly | Enhancer/lazy group/fetch access | Check enhancer and `isPropertyInitialized` |
| `unproxy()` emits SQL | Unproxy needs to initialize target | Use fetch plan if needed data is known ahead |

## 12. Measuring Intentional Loading

When investigating fetch behavior, enable Hibernate 6 SQL logging in development:

~~~properties
# Configure loggers via Logback/Log4j/framework:
# org.hibernate.SQL = DEBUG
# org.hibernate.orm.jdbc.bind = TRACE
~~~

The `org.hibernate.SQL` logger displays SQL; `org.hibernate.orm.jdbc.bind` can display bind parameters at TRACE. Do not enable bind tracing broadly in production if data contains personal or confidential information.

Hibernate statistics can also help:

~~~properties
hibernate.generate_statistics=true
~~~

Monitor:

- Entity fetch and collection fetch counts.
- Queries per use case.
- Cache hits/misses.
- Query duration and processing time.
- Result set row counts and collection sizes.
- Loaded state before/after the code block under investigation.

A low query count does not always mean fast: a large JOIN can return many duplicate rows. Conversely, a few batched small SELECTs may be better suited. Combine ORM logs with execution plans and DBMS monitoring.

## 13. Choosing the Appropriate API

| Goal | Choice |
| --- | --- |
| Portable code, check if attribute is loaded | `PersistenceUnitUtil.isLoaded(entity, "attribute")` |
| Portable code, check if entity is loaded | `PersistenceUnitUtil.isLoaded(entity)` |
| Check if entity is managed in current context | `EntityManager.contains(entity)` |
| Check if Hibernate proxy/collection is initialized | `Hibernate.isInitialized(value)` |
| Check lazy property with Hibernate enhancement | `Hibernate.isPropertyInitialized(entity, "property")` |
| Actively load proxy/collection while Session is open | `Hibernate.initialize(value)` |
| Retrieve target entity instead of proxy | `Hibernate.unproxy(value, EntityClass.class)` |
| Graph to load is known upfront | Fetch join or JPA EntityGraph |
| Only a few fields needed for response | DTO projection |
| Many lazy proxies/collections need group loading | Hibernate batch fetching |

## 14. Safe Handling Workflow

1. **Identify which object/attribute needs data.** Root entity, to-one, collection, or basic lazy property?
2. **Check state at the right level.** Use JPA `isLoaded` for portability, Hibernate `isInitialized`/`isPropertyInitialized` for provider specifics.
3. **Do not access getters merely to check.** Getters can initialize proxies and emit SQL.
4. **If needs are known upfront, define the fetch plan in the query.** Fetch join, EntityGraph, or DTO projection.
5. **If manual initialization is needed, do it inside an active transaction/session.** Use `Hibernate.initialize()` intentionally.
6. **Load only what is needed.** Avoid initializing large collections or entire graphs.
7. **Map to DTOs before closing the persistence context.** Do not let serializers/mappers emit unexpected SQL.
8. **If an object is already detached and lazy state is unloaded, open a new context and reload.** Do not try to use the old Session.
9. **Measure SQL and memory.** Check for N+1, row multiplication, and query plans.
10. **Keep fetch plans scoped to the use case.** Do not turn one screen's requirement into global EAGER.

## 15. Self-Check Exercises

1. A managed `PurchaseOrder` entity has an uninitialized `customer` proxy. Which question does `EntityManager.contains(order)` answer? Does it tell you whether customer is loaded?
2. Why does `order.getCustomer() != null` not prove the customer row has been loaded?
3. When should you use `PersistenceUnitUtil.isLoaded(order, "customer")` instead of `Hibernate.isInitialized(order.getCustomer())`?
4. Does `Hibernate.initialize(order.getItems())` guarantee every `item.getProduct()` is also initialized?
5. Why can calling `Hibernate.initialize()` after the Session closes not load an uninitialized proxy by itself?
6. A DTO mapper iterates 100 orders and calls `getCustomer().getName()`. What problem can arise? How do you choose a fetch plan?
7. When needing to check the lazy basic property `longDescription`, which Hibernate API fits?
8. If only the customer name is needed, why is a DTO projection or fetch join usually clearer than calling `unproxy()`?
9. Does `isLoaded(entity)` mean every association across the entire graph is loaded?
10. Why should entities with lazy proxies/collections not be returned directly through a JSON serializer?

**Hints:** (1) `contains` checks managed state, not loaded associations; (2) a proxy is non-null even when unloaded; (3) portable JPA API vs. Hibernate-specific API; (4) no, `initialize` only guarantees the collection is loaded; (5) no persistence context/Session remains; (6) N+1 or lazy exception; (7) `Hibernate.isPropertyInitialized`; (8) fetch plans define needs upfront; (9) no; (10) serializers can inadvertently trigger SQL or access state after the context closes.

## 16. References

- [Hibernate ORM 6.6 User Guide – Fetching](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching): proxies, lazy fetching, batch fetching, and fetching strategies.
- [Hibernate ORM 6.6 Javadocs – Hibernate](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Hibernate.html): `isInitialized`, `initialize`, `isPropertyInitialized`, and `unproxy`.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `PersistenceUnitUtil`, `PersistenceUtil`, load state, and `EntityManager`.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): select user guide/Javadocs matching your exact runtime version.

**Key principle to remember:** managed state, loaded state, and initialized state answer different questions. Use JPA `isLoaded` when portability is needed; use Hibernate `isInitialized` or `isPropertyInitialized` when observing specific proxies, collections, and lazy attributes. When needed data is known upfront, prefer an explicit fetch plan; only call `Hibernate.initialize()` inside an active Session and for the exact data required.
