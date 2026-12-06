# Checking Load State with PersistenceUnitUtil and PersistenceUtil in JPA

In **Jakarta Persistence (JPA)**, an entity retrieved from the database has not necessarily loaded all of its attributes and related associations. JPA can defer loading certain fields or collections via **lazy loading**. This avoids unnecessary queries and data transfer, yet raises an important question:

> Before accessing an attribute, how can you tell whether JPA has already loaded that attribute without accidentally triggering another query?

JPA provides two standard APIs to check:

- **`PersistenceUnitUtil`**: a utility tied to an `EntityManagerFactory`, i.e., a specific **persistence unit**.
- **`PersistenceUtil`**: a utility obtained via `Persistence.getPersistenceUtil()`, useful when code wants to check load state through the general mechanism of recognized persistence providers.

Both support `isLoaded(entity)` and `isLoaded(entity, attributeName)`. Key differences lie in **usage scope**, **how the utility object is obtained**, and the fact that `PersistenceUnitUtil` also provides `getIdentifier(entity)`.

This lesson places both tools in the context of the **Persistence Context**: a managed entity, a lazy reference, an unloaded collection, or a detached entity can yield different inspection results. Understanding load state is essential before designing APIs, DTO mappers, transaction handling, or N+1 query optimizations.

## 1. "Loaded" Does Not Mean "Managed"

First, distinguish two independent questions:

1. **Does the entity belong to the current persistence context?** This is a question of **managed/detached** state, checkable via `EntityManager.contains(entity)` in the appropriate context.
2. **Have the entity's values been populated from persistence yet?** This is a question of **load state**, checked via `PersistenceUnitUtil.isLoaded(...)` or `PersistenceUtil.isLoaded(...)`.

Example of a customer with multiple orders:

~~~text
Persistence context
    |
    +-- Customer#42  [managed]
          id = 42
          fullName = "Mai"
          orders = [not yet loaded]
                       |
                       | call customer.getOrders()
                       v
                     SELECT ... FROM purchase_orders
                     WHERE customer_id = 42
                       |
                       v
          orders = [Order#91, Order#92]
~~~

Here:

- `Customer#42` may already be **managed** right after `em.find(Customer.class, 42L)`.
- The `fullName` field may have been loaded with the customer row.
- The `orders` collection may be **unloaded**, even though the owning entity is managed.
- After loading the collection, the entity stays managed while the load state of the `orders` attribute changes.

Therefore, **`em.contains(customer) == true` does not prove `orders` is loaded**; conversely, a detached entity can still retain attributes that were loaded prior to detachment.

### 1.1. Why Not Call a Getter to "Check"?

The snippet below does more than check:

~~~java
int count = customer.getOrders().size();
~~~

Depending on the provider and collection mapping, such access can cause the ORM to run SQL to fetch data. Across many entities, calling getters in a loop easily produces **N+1 queries**. When the persistence context is closed and the collection is unloaded, it can raise lazy-loading errors depending on the provider.

When the goal is merely checking whether an attribute is loaded, use:

~~~java
boolean loaded =
    util.isLoaded(customer, "orders");
~~~

Load-state inspection APIs are designed **not to actively load the attribute being checked**.

## 2. Two Interfaces to Know

### 2.1. PersistenceUnitUtil

The `jakarta.persistence.PersistenceUnitUtil` interface is bound to a persistence unit:

~~~java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceUnitUtil;

PersistenceUnitUtil unitUtil =
    entityManagerFactory.getPersistenceUnitUtil();
~~~

Core operations:

~~~java
boolean entityLoaded = unitUtil.isLoaded(customer);

boolean ordersLoaded =
    unitUtil.isLoaded(customer, "orders");

Object primaryKey = unitUtil.getIdentifier(customer);
~~~

`getIdentifier(...)` is an extra capability of `PersistenceUnitUtil`. It retrieves the entity's identifier using ORM metadata in the persistence unit, without requiring the application to guess the `id` field or invoke getters on an entity proxy.

### 2.2. PersistenceUtil

The `jakarta.persistence.PersistenceUtil` interface is obtained via the `Persistence` class:

~~~java
import jakarta.persistence.Persistence;
import jakarta.persistence.PersistenceUtil;

PersistenceUtil persistenceUtil =
    Persistence.getPersistenceUtil();
~~~

Usage:

~~~java
boolean entityLoaded =
    persistenceUtil.isLoaded(customer);

boolean ordersLoaded =
    persistenceUtil.isLoaded(customer, "orders");
~~~

`PersistenceUtil` provides only load-state check operations within its scope; **it does not have a `getIdentifier(...)` method** like `PersistenceUnitUtil`.

### 2.3. Comparison Table

| Criterion | `PersistenceUnitUtil` | `PersistenceUtil` |
| --- | --- | --- |
| Jakarta namespace | `jakarta.persistence.PersistenceUnitUtil` | `jakarta.persistence.PersistenceUtil` |
| How obtained | `emf.getPersistenceUnitUtil()` | `Persistence.getPersistenceUtil()` |
| Bound to a specific persistence unit | Yes | Not bound to a specific `EntityManagerFactory` |
| Check whole entity | `isLoaded(entity)` | `isLoaded(entity)` |
| Check individual attribute | `isLoaded(entity, "attributeName")` | `isLoaded(entity, "attributeName")` |
| Get primary key via metadata | `getIdentifier(entity)` | Not available |
| Use case | Service/repository already holding EMF or knowing PU | Utility library/layer not wanting a specific EMF dependency |
| Caveat | Use with entities belonging to the right persistence unit | Provider must recognize the object to interpret state |

If you already have the `EntityManagerFactory` corresponding to the entity, `PersistenceUnitUtil` is usually the clearest choice because it explicitly expresses the persistence unit scope.

## 3. Model Example: Customer and PurchaseOrder

This lesson uses Java 17+ and the **Jakarta Persistence** namespace. In older JPA 2.x projects, corresponding package names start with `javax.persistence`; the principles distinguishing the two utilities remain similar, though dependencies must match the project version.

### 3.1. Customer Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    @OneToMany(
        mappedBy = "customer",
        cascade = CascadeType.PERSIST
    )
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {
    }

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public List<PurchaseOrder> getOrders() {
        return orders;
    }

    public void addOrder(PurchaseOrder order) {
        orders.add(order);
        order.attachCustomer(this);
    }
}
~~~

### 3.2. PurchaseOrder Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(
        fetch = FetchType.LAZY,
        optional = false
    )
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "order_number", nullable = false, length = 60)
    private String orderNumber;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    void attachCustomer(Customer customer) {
        this.customer = customer;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public String getOrderNumber() {
        return orderNumber;
    }
}
~~~

There are two notable lazy directions:

- `Customer.orders` is a `@OneToMany` collection. Without specifying fetch, the default for `@OneToMany` is **LAZY**.
- `PurchaseOrder.customer` is `@ManyToOne(fetch = FetchType.LAZY)`. The default for `@ManyToOne` is **EAGER**, so LAZY must be written explicitly here when wanting to defer loading the relationship.

Example schema:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(60) NOT NULL,
    CONSTRAINT fk_purchase_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

The tables and classes simply establish context for checking load state; `isLoaded` does not inspect SQL column names directly.

## 4. Using PersistenceUnitUtil to Check an Attribute

Example of an application managing `EntityManagerFactory emf` and `EntityManager em`:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceUnitUtil;

PersistenceUnitUtil util =
    emf.getPersistenceUnitUtil();

EntityManager em = emf.createEntityManager();
try {
    Customer customer = em.find(Customer.class, 42L);

    if (customer != null) {
        boolean nameLoaded =
            util.isLoaded(customer, "fullName");

        boolean ordersLoaded =
            util.isLoaded(customer, "orders");

        System.out.println("fullName loaded: " + nameLoaded);
        System.out.println("orders loaded: " + ordersLoaded);
    }
} finally {
    em.close();
}
~~~

`isLoaded(customer, "orders")` checks **the collection attribute** without calling `customer.getOrders()` to read elements.

### 4.1. Attribute Names Are Java Property/Field Names

In the model above:

~~~java
util.isLoaded(customer, "orders");
util.isLoaded(customer, "fullName");
~~~

are calls based on **JPA attribute names on the entity**.

Do not use table names or column names:

~~~java
// Not attribute names of Customer:
util.isLoaded(customer, "purchase_orders");
util.isLoaded(customer, "full_name");
~~~

`@Table(name = "customers")` and `@Column(name = "full_name")` describe physical storage; the load-state API uses the **mapped object model**.

If `@Access(AccessType.PROPERTY)` is used, the attribute name is the JPA property name derived from access metadata, not an arbitrary database name. In this example using field access, the `fullName` and `orders` attributes match the Java field names.

### 4.2. What Do True and False Results Mean?

~~~java
boolean ordersLoaded =
    util.isLoaded(customer, "orders");
~~~

- `true`: the provider determines the `orders` attribute is in the loaded state per the load-state contract.
- `false`: the attribute has not been determined as loaded; for typical lazy collections, this usually means the collection is uninitialized.
- The result **is not the number of SQL queries executed**.
- The result **does not tell how many elements the collection has** or whether it is empty.

For example, `ordersLoaded == true` can still correspond to `customer.getOrders().isEmpty() == true`. A loaded collection with zero records is completely normal.

### 4.3. Do Not Use Arbitrary Path Strings Like JPQL

JPQL can use paths:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.fullName = :name
~~~

However, `isLoaded(entity, attributeName)` takes **one mapped attribute name on the passed-in entity**, not a general path expression language like JPQL.

Therefore, do not assume the following string is understood by the standard:

~~~java
util.isLoaded(order, "customer.fullName");
~~~

Instead, check object by object:

~~~java
if (util.isLoaded(order, "customer")) {
    Customer owner = order.getCustomer();

    if (owner != null) {
        boolean nameLoaded =
            util.isLoaded(owner, "fullName");
    }
}
~~~

This check avoids touching the `customer` association while it is unloaded. With null values or proxy models, handle according to appropriate provider behavior.

## 5. isLoaded(entity) Differs from isLoaded(entity, attributeName)

This is the single easiest point to misunderstand.

### 5.1. isLoaded(entity)

~~~java
boolean loaded = util.isLoaded(customer);
~~~

Under JPA's entity loading contract, evaluating **whole-entity** load status primarily concerns attributes that must be loaded under **`FetchType.EAGER`**. Thus, an entity can be considered **loaded** even when one or more LAZY attributes remain uninitialized.

Common example:

~~~text
Customer#42
  id       : loaded
  fullName : loaded
  orders   : not loaded (LAZY)

isLoaded(customer)           -> may be true
isLoaded(customer, "orders") -> false
~~~

Do not write:

~~~java
if (util.isLoaded(customer)) {
    // WRONG INFERENCE: every LAZY relation is safe to traverse.
    for (PurchaseOrder order : customer.getOrders()) {
        // ...
    }
}
~~~

`isLoaded(customer)` **is not a promise that all LAZY associations have loaded**. When business logic needs to ensure a specific collection is available, ask directly via **`isLoaded(customer, "orders")`**.

### 5.2. isLoaded(entity, attributeName)

~~~java
boolean ordersLoaded =
    util.isLoaded(customer, "orders");
~~~

This is the more specific choice when wanting to know whether **one particular attribute has loaded**.

| Question | API to Use |
| --- | --- |
| Does the provider consider the entity loaded per overall load-state rules? | `isLoaded(entity)` |
| Is the `orders` collection currently in loaded state? | `isLoaded(customer, "orders")` |
| Is the `fullName` attribute loaded? | `isLoaded(customer, "fullName")` |
| What is the entity's ID as recognized by JPA? | `PersistenceUnitUtil.getIdentifier(entity)` |
| Is the entity currently managed in a specific `em`? | `em.contains(entity)` |
| How many SQL SELECTs were executed? | SQL logging, metrics, or provider statistics |

**Do not use `isLoaded(entity)` as a substitute for checking individual LAZY attributes.** The two overloads have different purposes.

### 5.3. True Does Not Mean "Zero Possibility of Further SQL"

Even when `isLoaded(customer, "orders") == true`, iterating over each `PurchaseOrder` and accessing `order.getCustomer()` or other unloaded associations can still trigger SQL.

A loaded collection confirms only the status of **that collection**. It does not prove **the entire nested object graph** is loaded:

~~~text
Customer.orders          : loaded
  |
  +-- Order#91           : accessible entity
        |
        +-- orderItems   : may still be LAZY
              |
              +-- product: may still be LAZY
~~~

Identify **the data traversal path** of the specific feature, then evaluate each relationship to be used.

## 6. Using PersistenceUtil When No Specific EntityManagerFactory Is Available

A standalone utility class can use `Persistence.getPersistenceUtil()`:

~~~java
package com.example.shop.util;

import jakarta.persistence.Persistence;
import jakarta.persistence.PersistenceUtil;

public final class LoadState {

    private LoadState() {
    }

    private static final PersistenceUtil UTIL =
        Persistence.getPersistenceUtil();

    public static boolean isAttributeLoaded(
            Object entity,
            String attributeName) {
        return UTIL.isLoaded(entity, attributeName);
    }

    public static boolean isEntityLoaded(Object entity) {
        return UTIL.isLoaded(entity);
    }
}
~~~

Usage:

~~~java
boolean loaded =
    LoadState.isAttributeLoaded(customer, "orders");
~~~

This fits when a module handles persistence objects without directly receiving an `EntityManagerFactory`, such as a mapping helper component or a shared utility library.

However, `PersistenceUtil` must be able to identify the provider managing the entity in the running environment. With multiple providers or multiple persistence units, detection behavior can depend on how providers are registered and how entities were instantiated. **Do not treat `PersistenceUtil` as an arbitrary Java object detector**, including objects not managed by JPA at all.

### 6.1. The Two Utilities Do Not Create the Same Kind of Object

~~~java
PersistenceUnitUtil unitUtil =
    emf.getPersistenceUnitUtil();

PersistenceUtil generalUtil =
    Persistence.getPersistenceUtil();
~~~

Both variables check load state, yet:

- `unitUtil` carries a specific persistence unit context.
- `generalUtil` uses the general persistence utility mechanism.
- `unitUtil` has `getIdentifier(...)`.
- `generalUtil` is not an `EntityManager` object; it has no `find`, `persist`, `flush`, or `clear`.

There is no standardized "load entire entity" method triggered merely by calling `isLoaded`. It is a **state-observation API**, not an API requesting eager fetching.

## 7. Getting the ID with PersistenceUnitUtil.getIdentifier

When a mapper or service needs an entity's primary key, `PersistenceUnitUtil` provides a helper:

~~~java
PersistenceUnitUtil util =
    emf.getPersistenceUnitUtil();

Object identifier = util.getIdentifier(customer);

if (identifier instanceof Long customerId) {
    System.out.println("Customer ID = " + customerId);
}
~~~

When the entity type is known:

~~~java
Long customerId =
    (Long) util.getIdentifier(customer);
~~~

Notes:

- The return type is `Object` because an ID can be `Long`, `UUID`, `String`, or a **composite key object** depending on the entity.
- For a new entity without an assigned ID yet, the result may have no value; do not assume every newly `new`ed object already has a key.
- For composite IDs, the value can be an instance of the mapped key class.
- Do not use `getIdentifier(...)` as a "new ID allocation service". It **reads an entity's identifier**, not generates keys.

### 7.1. IDs and Lazy References

Suppose you have an `orderId` key and the application obtains a reference:

~~~java
PurchaseOrder orderRef =
    em.getReference(PurchaseOrder.class, orderId);
~~~

A provider can return a proxy/reference without having to load all `PurchaseOrder` data yet. Retrieving the ID via persistence unit metadata can be useful when only the key is needed:

~~~java
Object id = util.getIdentifier(orderRef);
~~~

Do not call several other getters just to get an ID, causing the proxy to initialize unnecessarily. The state of the reference must be evaluated separately with `isLoaded(orderRef)` or `isLoaded(orderRef, "orderNumber")`.

**`getReference()` does not promise the object is fully populated.** When the provider must verify record existence or throw exceptions can differ depending on reference usage and provider. Use references only when transaction conditions and ID validity are understood.

## 8. Checking Load State Does Not Trigger Lazy Loading

A common pattern:

~~~java
PersistenceUnitUtil util =
    emf.getPersistenceUnitUtil();

Customer customer = em.find(Customer.class, customerId);

if (customer == null) {
    return;
}

if (util.isLoaded(customer, "orders")) {
    // Only process data already loaded per this code's goal.
    for (PurchaseOrder order : customer.getOrders()) {
        System.out.println(order.getOrderNumber());
    }
} else {
    System.out.println("orders not yet loaded");
}
~~~

Key point: calling `isLoaded(customer, "orders")` is designed not to trigger `SELECT purchase_orders ...`.

Yet distinguish **avoiding unintentional loading** from **fulfilling required business data**. If a function must return the list of orders, "skipping because unloaded" can leave the response missing data. When data is needed, **query properly**, rather than misusing `isLoaded` to arbitrarily omit fields.

### 8.1. Why Not Call Getter and Catch Exceptions?

Code like this is an unsuitable pattern for checking state:

~~~java
try {
    customer.getOrders().size();
    // Guessing data was loaded.
} catch (RuntimeException ex) {
    // Guessing data was not loaded.
}
~~~

Problems:

1. The getter can trigger unwanted queries.
2. The exception may stem from SQL, permissions, sessions, mappings, or other causes.
3. Catching overly broad exceptions masks real failures.
4. Reading data and checking state are mixed into one unclear action.

If only a boolean answer is needed, use `isLoaded`. If data is genuinely needed, execute an intentional fetch inside an appropriate transaction.

## 9. Managed Entities, Detached Entities, and Closed Persistence Contexts

### 9.1. Managed with an Unloaded LAZY Attribute

~~~java
Customer customer = em.find(Customer.class, customerId);

boolean managed = em.contains(customer);
boolean ordersLoaded = util.isLoaded(customer, "orders");
~~~

A possible outcome is:

~~~text
managed      = true
ordersLoaded = false
~~~

There is no contradiction: the entity is managed, yet the collection is permitted to load lazily.

### 9.2. After Loading the Collection

~~~java
customer.getOrders().size();

boolean ordersLoadedAfter =
    util.isLoaded(customer, "orders");
~~~

In ordinary lazy collection usage, accessing it as above can load the collection and subsequent status is reported as loaded. However, some providers have optimizations like **extra-lazy** or separate count-query handling, so do not rely on `size()` as a standard tool guaranteed to load **all elements** in every configuration.

To ensure a collection is loaded for business logic, use a fetch plan or explicit query rather than relying on a side effect like `size()`.

### 9.3. After Detach/Clear

~~~java
Customer customer = em.find(Customer.class, customerId);

boolean before =
    util.isLoaded(customer, "orders");

em.detach(customer);

boolean managedAfter =
    em.contains(customer); // false

boolean loadedAfter =
    util.isLoaded(customer, "orders");
~~~

Detaching causes the entity to no longer be tracked by the current context. **Detaching does not erase already-loaded values from the object.** If the collection was loaded before detach, the data can normally still be used on the detached object.

If the collection was unloaded and the provider needs a context/session to initialize it, calling a getter after detach can fail. With Hibernate, the typical error is `LazyInitializationException`. That error is provider-specific, not a mandatory standard exception name across every JPA implementation.

`isLoaded` is helpful for checking this condition, yet **do not treat it as the solution for an API designed around mandatory data**. In that case, load the data before detaching or use an appropriate DTO projection.

### 9.4. After EntityManager Closes

~~~java
Customer detachedCustomer;

EntityManager em = emf.createEntityManager();
try {
    detachedCustomer = em.find(Customer.class, customerId);
} finally {
    em.close();
}

boolean loaded =
    util.isLoaded(detachedCustomer, "orders");
~~~

For an entity obtained from the appropriate persistence unit, checking load state information remains a valid operation. However, at this point if `orders` is unloaded, do not access it in a way that forces the provider to issue SQL from a closed context.

Comparison table:

| State | `em.contains(entity)` | `isLoaded(entity, "orders")` |
| --- | --- | --- |
| Managed, orders unloaded | `true` | Can be `false` |
| Managed, orders loaded | `true` | `true` if provider recognizes as loaded |
| Detached, orders previously loaded | `false` in old/appropriate EM | Can still be `true` |
| Detached, orders unloaded | `false` | Can still be `false` |
| Non-entity DTO object | Not an object for evaluating managed entities | Do not use as a JPA entity |

The two columns describe **two different state axes**; do not infer one column's result from the other.

## 10. How Do FetchType.EAGER and LAZY Affect Things?

Associations have default fetch values in JPA:

| Mapping Type | Default Fetch in JPA | Remarks |
| --- | --- | --- |
| `@ManyToOne` | EAGER | Must specify `fetch = LAZY` when requesting lazy loading |
| `@OneToOne` | EAGER | LAZY on certain sides may depend on enhancement/provider |
| `@OneToMany` | LAZY | Usually a collection unloaded right after reading owner |
| `@ManyToMany` | LAZY | Watch for N+1 when iterating multiple owners |
| `@ElementCollection` | LAZY | Used for basic/embeddable collections |
| `@Basic` | EAGER | Can specify LAZY depending on provider support |

In JPA, **EAGER** is a requirement that the provider ensure the data is loaded per fetch semantics; it does not necessarily mandate using **a single SQL JOIN statement**. The provider may execute multiple SQL statements to satisfy eager fetching.

Conversely, **LAZY is a hint** allowing the provider to defer loading. Depending on provider, version, enhancement, and configuration, an attribute declared LAZY can still be loaded eagerly.

Therefore, never draw an absolute conclusion like:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

// WRONG CONCLUSION:
// isLoaded(order, "customer") is definitely false.
~~~

The actual result depends on how the provider materialized the attribute.

### 10.1. @Basic(fetch = LAZY) and Large Fields

For example:

~~~java
@Lob
@Basic(fetch = FetchType.LAZY)
@Column(name = "document_body")
private String documentBody;
~~~

Some providers require **bytecode enhancement** to actually defer loading this basic attribute. Do not judge solely from the annotation that `documentBody` is unloaded.

Use:

~~~java
boolean bodyLoaded =
    util.isLoaded(document, "documentBody");
~~~

and inspect SQL/provider behavior when evaluating load optimizations. Even when an attribute uses LAZY, `isLoaded(entity)` still does not substitute for `isLoaded(entity, "documentBody")` if you want to know that specific attribute's status.

## 11. Lazy Proxies and Reference Load State

A LAZY many-to-one association can be represented by a proxy or enhancement mechanism:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

boolean customerLoaded =
    util.isLoaded(order, "customer");
~~~

A situation you might encounter:

~~~text
PurchaseOrder#91 loaded
  |
  +-- customer -> Customer reference
                       |
                       +-- id may already be known
                       +-- fullName not yet loaded
~~~

Distinguish **the link having a reference attached** from **the target entity's data having been populated**. The provider can represent the association via a proxy without yet SELECTing the entire customer.

Several real-world scenarios:

- The provider already loaded the target in the same persistence context: check may return loaded.
- The provider only created a proxy: target may remain uninitialized.
- Null FK in an optional association: no target exists to load.
- A fetch join or entity graph already loaded the target: loaded state can differ.

Do not write logic relying on inspecting a proxy's concrete Java class with `getClass()` to infer load state. Using standard JPA APIs reduces coupling to proprietary ORM proxy mechanics.

## 12. Actively Fetching Data Instead of Only Asking State

`isLoaded` is not an operation that runs SQL to load data; if a feature **needs** orders, request fetching right in the query.

### 12.1. JPQL JOIN FETCH

~~~java
List<Customer> result = em.createQuery(
    """
    SELECT DISTINCT c
    FROM Customer c
    LEFT JOIN FETCH c.orders
    WHERE c.id = :id
    """,
    Customer.class
)
.setParameter("id", customerId)
.getResultList();

Customer customer =
    result.isEmpty() ? null : result.get(0);
~~~

`LEFT JOIN FETCH` requests fetching the `orders` collection alongside the selected customer. Using LEFT JOIN ensures a customer without orders still appears. `DISTINCT` in JPQL expresses the intent not to return duplicate parent entities in the logical result when joining a multi-row collection; SQL/providers may handle deduplication differently.

After the query, check status:

~~~java
if (customer != null) {
    boolean ordersLoaded =
        util.isLoaded(customer, "orders");
}
~~~

This is how `isLoaded` is used to **observe the outcome of a chosen fetch plan**, rather than relying on `isLoaded` to perform fetching itself.

**Pagination warning:** fetch-joining a one-to-many collection can multiply SQL rows by child element count and is unsuitable for normal offset pagination on the parent. For large lists, consider two-step queries, batch fetching, or dedicated projections.

### 12.2. EntityGraph

JPA allows declaring attributes to fetch via an entity graph:

~~~java
import jakarta.persistence.EntityGraph;
import java.util.Map;

EntityGraph<Customer> graph =
    em.createEntityGraph(Customer.class);

graph.addAttributeNodes("orders");

Customer customer = em.find(
    Customer.class,
    customerId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Meaning:

1. The graph declares `orders` as an attribute to be fetched.
2. `find` uses the graph to adjust the fetch plan.
3. Afterward, checking `isLoaded(customer, "orders")` helps observe loaded status.
4. How the provider generates SQL (JOIN or additional SELECTs) is not dictated solely by how the graph is written.

For JPA 2.x projects using the `javax.persistence` namespace, the corresponding hint name is `"javax.persistence.fetchgraph"`. Do not mix namespaces/hints across API generations arbitrarily.

### 12.3. DTO Projections

If an API only needs order numbers and customer names, materializing an object graph and checking lazy state is unnecessary:

~~~java
public record OrderSummary(
    Long orderId,
    String orderNumber,
    String customerName
) {
}
~~~

~~~java
List<OrderSummary> summaries = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderSummary(
        o.id,
        o.orderNumber,
        c.fullName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    ORDER BY o.id
    """,
    OrderSummary.class
).getResultList();
~~~

`OrderSummary` is a DTO, not a managed JPA entity. It carries values selected in the query. **Do not call `isLoaded(summary, "customerName")` as if the record were an entity with lazy attributes.**

When a response requires specific fields, a projection usually creates a clearer data contract than inspecting individual associations and deciding whether to return fields.

## 13. isLoaded Is Not a Query-Count Measurement Tool

Two runs can end in the same state yet execute different numbers of SQL statements:

~~~text
Run A: fetch Customer, then lazy-load orders via a separate SELECT.
Run B: JOIN FETCH Customer along with orders in the main SELECT.

At the end of both:
isLoaded(customer, "orders") == true
~~~

`isLoaded` answers **current state**. It does not answer:

- How many `SELECT`s ran?
- Was data retrieved from the database or second-level cache?
- Did N+1 queries occur before checking?
- Did the provider split a fetch join into multiple SQL statements?
- How many rows were read from tables and how many bytes crossed the network?

To evaluate these questions, use **SQL logging**, provider statistics, or database observability tools. For example, Hibernate has proprietary statistics APIs; they are useful for performance measurement yet not part of standard `PersistenceUtil`.

### 13.1. N+1 When Looping Over Multiple Customers

For example:

~~~java
List<Customer> customers =
    em.createQuery(
        "SELECT c FROM Customer c",
        Customer.class
    ).getResultList();

for (Customer c : customers) {
    System.out.println(c.getOrders().size());
}
~~~

With common lazy fetching, the provider may run one query fetching customers, then one query fetching orders for each customer: **1 + N queries**.

Adding:

~~~java
for (Customer c : customers) {
    System.out.println(
        util.isLoaded(c, "orders")
    );
}
~~~

only helps observe which collections are loaded; it does not eliminate N+1. To optimize, design fetch plans or queries suited to the data and pagination requirements.

**Avoid the "access collection only if already loaded" workaround** if the business contract mandates order data: that silently omits data rather than fixing the query.

## 14. Use in Services, Mappers, and Serializers

### 14.1. Checking to Avoid Accidentally Touching Lazy Associations

Suppose there is an optional mapper that includes the list of order numbers only if the collection is already available in scope:

~~~java
public record CustomerPreview(
    Long id,
    String fullName,
    java.util.List<String> orderNumbers
) {
}
~~~

~~~java
public CustomerPreview toPreview(
        Customer customer,
        PersistenceUnitUtil util) {

    java.util.List<String> numbers = null;

    if (util.isLoaded(customer, "orders")) {
        numbers = customer.getOrders().stream()
            .map(PurchaseOrder::getOrderNumber)
            .toList();
    }

    return new CustomerPreview(
        customer.getId(),
        customer.getFullName(),
        numbers
    );
}
~~~

This illustrates an **optional mapper** with a clear contract: `orderNumbers == null` means data was omitted from the preview because the collection was not loaded. If the API needs to distinguish three states—"not fetched", "fetched and empty", "fetched and populated"—design a response type explicitly representing those three states.

**Do not use this pattern to silently hide mandatory data.** If callers need full order numbers, the service must fetch them deliberately and pass them to the mapper under deterministic conditions.

### 14.2. Avoid Serializing Entities Directly to JSON

When an API returns a `Customer` entity directly, the serializer can follow `getOrders()`:

~~~text
HTTP controller
    |
    +-- return Customer entity
            |
            +-- JSON serializer calls getOrders()
                    |
                    +-- unexpected lazy-load SQL
                        or error if context closed
~~~

`isLoaded` can help some JPA-integrated serializers avoid touching unloaded attributes. However, using load state as a criterion to omit fields can make JSON shape depend on accidental fetch plans of a request.

A clearer strategy is usually:

1. Define response DTOs for each API.
2. Query all fields needed for exposure.
3. Map from loaded data inside an appropriate transaction.
4. Do not let serializers automatically traverse every entity association.

### 14.3. Using in Jakarta EE

When a container manages EntityManagers:

~~~java
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceUnit;
import jakarta.persistence.PersistenceUnitUtil;

@Stateless
public class CustomerReader {

    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    @PersistenceUnit(unitName = "shopPU")
    private EntityManagerFactory emf;

    public boolean areOrdersLoaded(Long id) {
        Customer customer = em.find(Customer.class, id);
        if (customer == null) {
            return false;
        }

        PersistenceUnitUtil util =
            emf.getPersistenceUnitUtil();

        return util.isLoaded(customer, "orders");
    }
}
~~~

Returning a boolean only illustrates the API; in real business services, `false` due to **customer not found** should be distinguished from `false` due to **unloaded collection**. You can return a status DTO, `Optional`, or appropriate domain exception instead of conflating both causes if callers need clarity.

In Jakarta EE container-managed transactions, do not call `em.getTransaction().begin()` as with RESOURCE_LOCAL. The framework/container manages transaction boundaries appropriately.

## 15. Multiple Persistence Units and Choosing the Right Utility

An application may have multiple persistence units, for example:

~~~text
shopPU         -> customers, purchase_orders
reportingPU    -> reporting_snapshots, audit_records
~~~

When you know an entity belongs to `shopPU`:

~~~java
PersistenceUnitUtil shopUtil =
    shopEntityManagerFactory.getPersistenceUnitUtil();
~~~

ties questions about the entity to the exact metadata context.

If utility code receives only `Object entity` without knowing which PU it came from, `Persistence.getPersistenceUtil()` can provide a general checking mechanism. However, do not use it to deduce which PU an object belongs to, which DB it exists in, or whether access is permitted.

### 15.1. POJOs and DTOs Are Not Valid Inspection Targets

An ordinary object:

~~~java
public record CustomerCard(
    Long id,
    String fullName
) {
}
~~~

has no JPA identity or lazy associations. Therefore:

~~~java
CustomerCard card =
    new CustomerCard(42L, "Mai");

// Do not treat this as checking entity lazy state:
persistenceUtil.isLoaded(card);
~~~

has no application value akin to checking a managed JPA entity. Depending on the API and provider, non-entity objects or nonexistent attributes can lead to provider-specific behavior or even exceptions. Restrict `isLoaded` to objects belonging to a supported JPA model.

### 15.2. Invalid Attribute Names

Do not write:

~~~java
util.isLoaded(customer, "orders[0]");
util.isLoaded(customer, "orders.customer");
util.isLoaded(customer, "customer_id");
~~~

These three strings are not valid attribute names on `Customer` in the example. `isLoaded` is not an expression evaluator, does not index collections, and does not interpret foreign key column names.

If attribute names come from external input, validate them against metadata or an application allowlist rather than passing arbitrary strings.

## 16. Pitfalls Regarding Result Accuracy

### 16.1. Entity Loaded Yet a Lazy Collection Unloaded

~~~java
util.isLoaded(customer)            // May be true
util.isLoaded(customer, "orders")   // May be false
~~~

This is not a bug. `isLoaded(entity)` has different semantics from `isLoaded(entity, attributeName)`; do not treat the two checks as interchangeable.

### 16.2. FetchType.LAZY Yet Attribute Already Loaded

~~~java
@OneToMany(fetch = FetchType.LAZY, mappedBy = "customer")
private List<PurchaseOrder> orders;
~~~

The LAZY annotation does not mean status will always be false. The collection may already have been loaded via fetch join, entity graph, prior access, or another fetch decision by the provider.

### 16.3. Loaded Attribute Does Not Mean Nested Associations Are Loaded

~~~java
util.isLoaded(customer, "orders") // true
~~~

does not mean every lazy property of every `PurchaseOrder` in the list is loaded. Explicitly identify **which nodes in the object graph** the application is about to access.

### 16.4. Caching Cannot Be Inferred from isLoaded

If data came from the second-level cache instead of a SQL query, the attribute can still be reported as loaded. `isLoaded` does not distinguish the source of the load.

### 16.5. After flush, Lazy Attributes Are Not Necessarily Loaded

~~~java
em.flush();
~~~

is an operation **synchronizing modified data** down to the database, not a request to load all LAZY collections. Do not use `flush` as a solution to "initialize the entire entity graph".

### 16.6. Load State Does Not Reflect Latest Database Data

A loaded entity may have been modified by another transaction. `isLoaded` does not mean data is the latest, valid for business rules, or refreshed from the DB.

If concurrent updates must be handled, use transaction isolation, optimistic locking (e.g., `@Version`), pessimistic locking, or refresh where appropriate. `isLoaded` provides only **load status**, not cross-transaction data synchronization status.

## 17. When Should Provider-Specific APIs Be Used?

In Hibernate, APIs exist such as:

~~~java
// Depends on Hibernate, not Jakarta Persistence API:
org.hibernate.Hibernate.isInitialized(object);
~~~

This can be useful for checking proxies/collections under Hibernate's mechanics in a project with a fixed provider. However:

- `Hibernate.isInitialized` is not portable to EclipseLink or other JPA providers.
- Semantics and proxy/collection handling can differ from `PersistenceUnitUtil.isLoaded(...)` in complex cases.
- When only needing to check a standard JPA attribute, consider the standard API first.
- Do not mix application logic with provider internals merely to patch an ill-designed fetch plan.

| Goal | Appropriate Tool |
| --- | --- |
| Check whether a JPA attribute is loaded | `PersistenceUnitUtil.isLoaded(entity, name)` |
| Don't know specific EMF, need general persistence helper | `Persistence.getPersistenceUtil()` |
| Get ID via persistence unit metadata | `PersistenceUnitUtil.getIdentifier(entity)` |
| Know whether entity is managed in current EM | `EntityManager.contains(entity)` |
| Check Hibernate-specific proxy state | `Hibernate.isInitialized` if provider coupling is acceptable |
| Proactively load exact data needed for API | Fetch join, entity graph, or projection |
| Count SQL and detect N+1 | SQL logs, metrics, and provider statistics |

## 18. Common Errors and Resolutions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `isLoaded(entity) == true` yet accessing collection still runs SQL | EAGER part of entity loaded, collection still LAZY | Check `isLoaded(entity, "collectionName")` |
| Calling `getOrders()` to "check" triggers SQL | Getter triggers lazy loading | Use `isLoaded` when only load state is needed |
| Lazy-loading error after closing EM | Association unloaded, yet code keeps dereferencing | Fetch data before detach/close, or use DTO queries |
| `isLoaded` always true even though field is `LAZY` | Provider fetched eagerly or config lacks lazy basic support | Check fetch plan and enhancement/provider capability |
| `isLoaded(entity, "full_name")` invalid | Used SQL column name instead of Java attribute | Change to `"fullName"` |
| Tried `isLoaded(entity, "orders[0]")` | API does not evaluate arbitrary index/path syntax | Check direct entity attributes |
| `PersistenceUtil` lacks `getIdentifier` | Confused the two interfaces | Use `emf.getPersistenceUnitUtil().getIdentifier(...)` |
| Called `flush()` yet collection still unloaded | Flush is not eager fetch | Choose required query/fetch plan |
| `em.contains(entity) == false` yet data still readable | Detached entity retains already-loaded values | Distinguish managed state from loaded state |
| Queries hit N+1 despite adding isLoaded | isLoaded only observes; does not optimize fetching | Use fetch join, batch fetching, or DTO projections |
| DTO has `id` yet not recognized by JPA | DTO is not an entity | Do not use `isLoaded` to evaluate DTOs |
| Read loaded entity yet data is stale | Another transaction updated DB | Use appropriate concurrency/refresh, do not infer from load state |
| Rigid test "LAZY always false" fails | LAZY is a hint and provider may fetch early | Check actual conditions instead of rigid assumptions |
| Collection state is loaded yet elements trigger SQL | Relationships of elements remain LAZY | Evaluate object graph to the exact depth used |

## 19. Practice Exercises

### Exercise 1. Distinguish Two Overloads

You have a `Customer` entity with `fullName` and `orders` declared lazy. Code:

~~~java
boolean a = util.isLoaded(customer);
boolean b = util.isLoaded(customer, "orders");
~~~

**Question:** Can `a == true` and `b == false` happen?

**Answer:** Yes. `isLoaded(entity)` does not mean all lazy attributes have loaded. To know about the `orders` collection, check that specific attribute.

### Exercise 2. Which Attribute Names Are Valid?

Entity has:

~~~java
@Column(name = "full_name")
private String fullName;

@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
~~~

Calls:

~~~java
util.isLoaded(customer, "fullName");
util.isLoaded(customer, "full_name");
util.isLoaded(customer, "orders");
~~~

**Answer:** `"fullName"` and `"orders"` are mapped Java attribute names. `"full_name"` is a physical column name, not the corresponding attribute name.

### Exercise 3. Check Without Running a Query

You only want to log whether `orders` is loaded, without emitting a query to fetch orders.

**Answer:**

~~~java
boolean loaded =
    emf.getPersistenceUnitUtil()
       .isLoaded(customer, "orders");

System.out.println("orders loaded = " + loaded);
~~~

Do not use `customer.getOrders().size()` as a pure check.

### Exercise 4. Entity Detached Yet Orders Already Loaded

Before closing `EntityManager`, the application loaded the `orders` collection. After closing, the entity is no longer managed.

**Question:** Must `isLoaded(customer, "orders")` necessarily be false?

**Answer:** No. Detaching does not erase already-loaded data. Load state and managed/detached status are two separate properties.

### Exercise 5. Only Need the ID of a Proxy

A service has a JPA reference to `PurchaseOrder` and needs the ID without reading all fields.

**Answer:**

~~~java
Object id =
    emf.getPersistenceUnitUtil()
       .getIdentifier(orderReference);
~~~

This API retrieves the identifier using persistence unit metadata, distinct from checking lazy attributes.

### Exercise 6. Must All Order Numbers Be Returned in the API Response?

The response contract requires a complete `orderNumbers` field. The customer's collection is currently unloaded.

**Answer:** Do not use `if (isLoaded) ... else []` to return a fake empty list. Query or fetch the order numbers before constructing the DTO, because the data is mandatory under the API contract.

### Exercise 7. Does isLoaded Detect N+1?

A loop over 100 customers emitted many SELECTs loading order collections. At the end of the loop `isLoaded(c, "orders")` returns true.

**Answer:** True only states the collection is currently loaded; it does not reveal query counts or whether data came from cache. Use SQL logging/metrics to detect N+1, then design an appropriate fetch plan.

### Exercise 8. PersistenceUtil or PersistenceUnitUtil?

You are in a repository/service that already has `EntityManagerFactory` for `shopPU` and need to both check `orders` and retrieve the ID.

**Answer:** Use `PersistenceUnitUtil` from `emf.getPersistenceUnitUtil()` because the PU is known and `getIdentifier` is needed. `PersistenceUtil` fits better when only general checks are needed without holding a specific EMF.

### Exercise 9. What Does isLoaded(customer, "orders") == true Mean?

**Answer:** The `orders` collection is considered loaded. Do not infer that every relationship on every `PurchaseOrder` is loaded, do not infer zero SQL ran, and do not infer the data was just refreshed from the database.

### Exercise 10. Does Flush Trigger Lazy Loading?

~~~java
em.flush();
boolean loaded = util.isLoaded(customer, "orders");
~~~

**Answer:** Flush synchronizes changes with the database; it does not request loading lazy collections. Loaded status depends on how data was fetched, not merely because flush was called.

## 20. Takeaways

- **`PersistenceUnitUtil`** is obtained from `EntityManagerFactory.getPersistenceUnitUtil()`, bound to a persistence unit, and supports both `isLoaded(...)` and `getIdentifier(...)`.
- **`PersistenceUtil`** is obtained from `Persistence.getPersistenceUtil()`, providing general load checks without needing a specific EMF.
- **`isLoaded(entity)` does not prove every LAZY attribute is loaded**; for a specific collection or field, use `isLoaded(entity, "attributeName")`.
- **`attributeName` is the JPA-mapped Java attribute name**, not a SQL column name or arbitrary path expression.
- **Load state differs from managed state.** `em.contains(entity)` tells association with a specific persistence context; `isLoaded` tells populated data state.
- **Checking load state is not an active fetch operation.** When business logic needs data, use JPQL fetch joins, entity graphs, or DTO projections.
- **A loaded result does not measure performance and does not guarantee the latest data.** Count SQL/N+1 with observability tools; handle concurrency with appropriate transaction/locking mechanisms.
- **Do not use isLoaded on DTOs** as if DTOs were entities; this API applies to JPA objects belonging to an appropriate persistence unit/provider.

The right question to ask before every LAZY association access is: **"Do I only need to know whether the data has been loaded, or does the business logic actually need to load that data?"** If you only need to know, use `isLoaded`. If you need the data, design fetch plans and transaction boundaries to load exactly what is needed, then convert to DTOs or process intentionally within the persistence context.
