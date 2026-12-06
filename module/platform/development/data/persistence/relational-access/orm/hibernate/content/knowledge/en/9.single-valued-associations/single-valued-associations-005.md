# Deferred references and conditions to avoid eager entity loading in Hibernate ORM

In Java applications, an entity often holds a reference to another entity, such as `Order.customer`, `Invoice.account`, or `User.profile`. That is a **single-valued association** (*to-one association*): a property referencing at most one object, typically mapped with `@ManyToOne` or `@OneToOne`.

A common point of confusion is that **loading an entity does not necessarily require loading every entity it references**, yet declaring `fetch = FetchType.LAZY` **does not by itself guarantee** Hibernate will avoid every extra query or avoid loading the target object in all situations.

Hibernate can defer loading the related entity using a **proxy**, **bytecode enhancement**, or a fetching strategy appropriate for the mapping and framework version. That decision depends on whether Hibernate already knows the target entity's identifier, whether it must check if the relationship exists, whether the entity class satisfies proxy creation conditions, and how application code accesses properties.

This lesson explains that mechanism, key exceptions, and how to design queries for predictable behavior.

## 1. What is a single-valued association?

Hibernate ORM provides two common single-valued association mappings:

- **`@ManyToOne`**: multiple entities reference a single entity. For example, each order belongs to one customer.
- **`@OneToOne`**: an entity has at most one related entity, represented by a foreign key with a unique constraint, a shared primary key, or an equivalent mapping strategy.

Example of two entities:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(nullable = false, length = 100)
    private String name;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
}
```

In the database, a typical storage layout:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id)
);
```

In Java, `order.getCustomer()` is an object reference. In the `purchase_orders` table, Hibernate only needs the foreign key value `customer_id` to know which customer the order relates to.

**The lazy loading question:** when querying an order, does Hibernate have to execute an extra `SELECT` to load `Customer` right away?

## 2. How do EAGER and LAZY differ?

Jakarta Persistence defines two values for `FetchType`:

- **`EAGER`**: requires the provider to eagerly fetch the association's state per eager fetch contracts.
- **`LAZY`**: allows the provider to defer fetching; according to the specification, it is a **hint** to the provider to load on demand.

For `@ManyToOne` and `@OneToOne`, the **Jakarta Persistence default is EAGER** if `fetch` is omitted.

Example:

```java
@ManyToOne
private Customer customer; // Defaults to EAGER.

@ManyToOne(fetch = FetchType.LAZY)
private Customer lazyCustomer;
```

To actively avoid loading related objects when unnecessary, explicitly declare `LAZY` on suitable relationships. However, understand its limits:

> `FetchType.LAZY` expresses the intent to defer; Hibernate may still need to load the related entity or run additional SQL due to mapping structure, query plans, `null`-determination requirements, or provider-specific behavior.

Do not equate `LAZY` with "never queries the target object" or "getters will never trigger SQL."

### Distinguishing three scenarios often conflated into one

| Behavior | What happens? | Meaning |
|---|---|---|
| **Eager fetch** | The related object is loaded as part of fetching the main entity | May use a join or a secondary query; not always a single SQL statement |
| **Lazy proxy** | Hibernate puts a stand-in object in the association property; real data loads when needed | Can hold the reference without loading every column of the target entity |
| **Lazy attribute via enhancement** | Hibernate intercepts property/association access via enhanced bytecode | Does not necessarily rely on subclass proxies; depends on config and mapping |

Therefore, ask **has Hibernate loaded the target entity's data yet?** rather than only asking **is the Java field non-`null`?**

## 3. How Hibernate uses proxies for `@ManyToOne`

With `@ManyToOne` on the side holding the foreign key, Hibernate has usually already read `customer_id` when loading the order row. If `customer_id = 15`, the framework already knows the **identifier of the target Customer** without knowing its name, address, or other attributes.

Suppose:

```text
purchase_orders
+-----+-------------+
| id  | customer_id |
+-----+-------------+
| 101 | 15          |
+-----+-------------+

customers
+----+----------+
| id | name     |
+----+----------+
| 15 | Ngoc An  |
+----+----------+
```

If the mapping allows a lazy proxy:

```text
SELECT id, customer_id
FROM purchase_orders
WHERE id = 101
               |
               v
PurchaseOrder { id=101 }
        |
        +--> customer: Hibernate proxy
                      { identifier=15 }
                      [name not yet loaded]
               |
               | order.getCustomer().getName()
               v
SELECT id, name
FROM customers
WHERE id = 15
               |
               v
Customer data is initialized
```

Key takeaway: Hibernate **does not need to read the entire Customer just to build a reference from a known foreign key**. The proxy holds enough identifying info to defer querying the target data.

### Execution trace example

```java
EntityManager em = entityManagerFactory.createEntityManager();
try {
    PurchaseOrder order = em.find(PurchaseOrder.class, 101L);

    Customer customer = order.getCustomer();
    // If lazy proxy is active, SELECT customers is not necessarily needed yet.

    String name = customer.getName();
    // When name data is absent, Hibernate may SELECT customers here.
} finally {
    em.close();
}
```

This example assumes the `PurchaseOrder` entity has the mapping from earlier and no fetch plan forces an eager load. In real code, read operations should be placed inside an appropriate transaction to maintain required consistency scope. Some load paths and caches may result in no secondary SQL even though the association is configured lazy.

### Calling an association getter does not always load the target entity

```java
Customer customer = order.getCustomer();
```

With proxy-based lazy loading, the statement above usually just returns a proxy. Only when accessing actual `Customer` data must the proxy initialize.

However:

- You can only rely on this when the mapping and bytecode/proxy setup actually support it.
- Methods called on the proxy may trigger initialization depending on the method body.
- Some identifier access patterns are handled by Hibernate without initializing the proxy; exact behavior depends on mapping and version.

Do not generalize the behavior of a single getter across every Hibernate configuration.

## 4. Conditions for a single-valued association to actually be deferred

Whether `@ManyToOne(fetch = LAZY)` works as expected generally depends on the following conditions.

### 4.1. Hibernate knows the target's identifier

On the `@ManyToOne` owning side, the foreign key in the source row typically gives Hibernate the target entity's ID. If `customer_id` is non-null, Hibernate can construct a proxy for `Customer(id=15)` without querying `customers`.

If the foreign key is null and the association is nullable, Hibernate can return `null` immediately:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "reviewer_id")
private User reviewer;
```

For a row with `reviewer_id IS NULL`, no proxy is needed to represent a non-existent reviewer.

### 4.2. The mapping does not force eager fetching

If the annotation defaults to `EAGER`, an entity graph requests loading the association, or a query uses `JOIN FETCH`, Hibernate can retrieve the target entity right when loading the source.

Proactive fetch example:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", 101L)
    .getResultList();
```

When a query requests `JOIN FETCH`, even if the mapping is `LAZY`, the query result loads the association according to the fetch plan.

### 4.3. The target entity can be proxied, or Hibernate uses suitable enhancement

With traditional proxies, Hibernate needs to generate a proxy class representing the entity. Designs that can interfere include:

- A `final` entity class or structure that prevents generating an appropriate proxy subclass.
- A no-arg constructor that the provider/proxy cannot access as required.
- Methods needing proxy interception declared `final` or otherwise restricted.
- Entities and bytecode packaged in ways incompatible with the proxy/enhancement mechanism.

As a simple rule, use a normal Java entity:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String name;

    protected Customer() {}
}
```

Jakarta Persistence requires an appropriate no-arg constructor for entities, typically `public` or `protected`. Proxy generation also depends on Hibernate's technical implementation. **Not every unproxyable entity breaks the whole ORM**, though lazy intent may require an alternative mechanism or fail to defer as expected.

**Bytecode enhancement** lets Hibernate intercept at the property-access level and can support forms of lazy loading not relying solely on subclass proxies. Specific applicability depends on Hibernate version and build/runtime configuration; do not assume merely declaring `LAZY` enables enhancement.

### 4.4. Session and persistence context state allow later loading

Hibernate needs a valid Session/persistence context to load data when a lazy association is accessed.

Example:

```java
PurchaseOrder order;
try (Session session = sessionFactory.openSession()) {
    order = session.find(PurchaseOrder.class, 101L);
}
// session is closed.

String name = order.getCustomer().getName();
// If Customer is uninitialized, this may throw LazyInitializationException.
```

`LAZY` does not extend the Session's lifecycle. When application code needs information from the target entity, access it within the proper managed scope or query the needed return data upfront.

### 4.5. Application code does not accidentally initialize the association

Even if Hibernate builds a proxy cleanly, calling code can trigger loading by:

- Calling a getter for target data, e.g., `order.getCustomer().getName()`.
- Logging the entire entity if `toString()` traverses associations.
- Serializing the entity directly to JSON where the serializer walks into nested objects.
- Comparing `equals()`/`hashCode()` when implementations access lazy properties.
- Using a debugger that renders all properties or automatically calls `toString()`.
- Using a mapper that copies the entire object graph into a DTO even when the UI needs only a few fields.

Thus, **Hibernate's ability to defer** and **whether the application actually leaves data unloaded** are two separate concerns.

## 5. `@OneToOne`: a single-valued association harder to make lazy on the inverse side

`@OneToOne` behaves very differently from `@ManyToOne`, especially when **bidirectional** and the foreign key sits in the other entity's table.

Suppose an account may have a detailed profile.

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL
);

CREATE TABLE account_profiles (
    id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE REFERENCES accounts(id),
    bio VARCHAR(1000)
);
```

Entity on the foreign-key-owning side:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false, unique = true)
    private Account account;

    protected AccountProfile() {}

    public Long getId() { return id; }
    public Account getAccount() { return account; }
}
```

Entity on the inverse side:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "accounts")
public class Account {
    @Id
    private Long id;

    private String username;

    @OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
    private AccountProfile profile;

    protected Account() {}

    public Long getId() { return id; }
    public AccountProfile getProfile() { return profile; }
}
```

Observe the difference:

- When loading `AccountProfile`, the `account_id` column sits right in the source row. Hibernate knows the target `Account`'s ID and can use a proxy.
- When loading `Account`, the `accounts` row **does not contain `account_profile.id` or a column indicating whether a profile exists**. To return `null` when absent or a valid reference when present, Hibernate may have to query `account_profiles`.

On the inverse side of a separate-foreign-key **nullable/optional** `@OneToOne`, inspecting the `accounts` row alone usually cannot tell if a profile exists:

```text
accounts:
  id = 10
  [no profile_id column]

account_profiles:
  id = 90, account_id = 10
  or no row at all for account 10

When loading Account(10), Hibernate must distinguish:
  profile == null
  vs.
  profile -> AccountProfile(...)
```

This is one practical reason declaring `fetch = LAZY` on the inverse side of `@OneToOne` can **fail to prevent extra queries**.

### Does `optional = false` solve this automatically?

`optional = false` declares the relationship required in mapping metadata, helping Hibernate reason in certain cases. However:

- It is only valid if the database and business rules truly guarantee the target object exists.
- On the inverse side, if the target entity's ID cannot be derived from the source entity's ID, knowing the relationship is required may still not suffice to build the right reference without querying.
- Inverse one-to-one lazy behavior varies across Hibernate versions, proxy/enhancement setups, and key structures.

Therefore, **do not treat `optional = false` as a guaranteed "switch" to eliminate all secondary SQL**. It is a semantic mapping constraint, not a substitute for key design and referenceability.

## 6. How do shared primary keys and `@MapsId` help?

A common `@OneToOne` variant is a **shared primary key**: the profile's primary key is also the foreign key to the account.

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL
);

CREATE TABLE account_profiles (
    id BIGINT PRIMARY KEY REFERENCES accounts(id),
    bio VARCHAR(1000)
);
```

Profile-side mapping:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId
    @JoinColumn(name = "id")
    private Account account;

    private String bio;

    protected AccountProfile() {}
}
```

Account-side mapping:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "accounts")
public class Account {
    @Id
    private Long id;

    private String username;

    @OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
    private AccountProfile profile;

    protected Account() {}
}
```

With a shared primary key, if `Account.id = 10`, then `AccountProfile`, **if it exists**, also has ID 10. Hibernate can know the profile's ID without reading a separate foreign key from the target table.

Still, we must distinguish:

1. **Knowing the profile's potential ID.**
2. **Knowing whether the profile actually exists.**

If the profile is optional and might not be created yet, knowing the potential ID **does not prove the row exists**. Hibernate may need to verify existence, or use enhancement/another strategy to defer checking until a property is accessed.

If the relationship is guaranteed required by design and actual invariants, Hibernate has more basis to avoid eager queries. Yet the exact mechanism still depends on mapping/version and data state; setting `optional = false` on a genuinely optional relationship just to reduce SQL violates semantics.

### Unidirectional is often simpler when reverse traversal is unneeded

If the use case only needs to navigate from `AccountProfile` to `Account`, declaring `Account.profile` is not mandatory. A unidirectional relationship solely on the FK-holding side is usually simpler and produces fewer reverse existence-check requirements.

Only add reverse navigation when a business need demands it; bidirectional mapping is not inherently "better" than unidirectional.

## 7. What is a proxy and what can be read without loading the target?

A **Hibernate proxy** is an object standing in for a target entity. It typically holds the identifier and can be initialized later when code needs real state.

Suppose:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);

Customer customer = order.getCustomer();
```

At this point, if a lazy proxy was successfully created, `customer` is **non-null** yet may still hold unloaded data.

### Is accessing the identifier always query-free?

In many cases, a Hibernate proxy can supply its ID without initializing the full entity:

```java
Long id = order.getCustomer().getId();
```

However, do not elevate that into a universal promise that "any getter named `getId()` is always free." Behavior depends on how Hibernate identifies the identifier getter, property/field access mode, bytecode enhancement, proxy type, and certain compliance settings.

If you only need the related ID, an approach with **predictable cost** is planning a DTO query or mapping the foreign key column separately in a controlled design. Avoid guessing proxy behavior in an endpoint loading tens of thousands of records.

### Checking whether a proxy is initialized

Hibernate provides an API to inspect initialization state:

```java
import org.hibernate.Hibernate;

Customer customer = order.getCustomer();

boolean initialized = Hibernate.isInitialized(customer);
```

`Hibernate.isInitialized(...)` helps observe lazy loading state in Hibernate applications. For entities already loaded in the persistence context/cache, the result may already be initialized before the getter is called; that does not contradict a `LAZY` declaration.

To force loading data inside a valid Session:

```java
Hibernate.initialize(customer);
```

This call initializes a lazy value; it **does not fix resource lifecycles**. If the required Session is already closed and data is unloaded, initialization can fail.

### `getReference()` vs. `find()`

`EntityManager.find(...)` normally searches for and loads the entity:

```java
Customer customer = em.find(Customer.class, 15L);
```

`EntityManager.getReference(...)` requests a reference that can defer data access:

```java
Customer customerReference =
    em.getReference(Customer.class, 15L);
```

In Hibernate, `getReference` can often return a proxy without executing `SELECT` immediately. It is useful when **assigning an association by a known ID**:

```java
PurchaseOrder order = new PurchaseOrder();
order.setCustomer(em.getReference(Customer.class, customerId));
em.persist(order);
```

This example assumes the entity has suitable constructors and setters and runs inside a valid transaction. There is no need to fetch the whole Customer just to set the order's foreign key.

**Note:** `getReference` does not immediately verify that the customer row actually exists. If the ID does not exist, an error may appear only when the proxy is used or when the foreign key constraint is checked; behavior varies by provider and database. When business rules require confirming the Customer exists and the user has permission to reference it, perform appropriate checks.

## 8. Bytecode enhancement and lazy loading without traditional proxies

Subclass proxies are a common deferral mechanism, though not the only one. **Hibernate bytecode enhancement** modifies entity bytecode to support capabilities such as:

- Intercepting property access to defer data loading.
- Dirty tracking of properties in certain configurations.
- Providing lazy initialization strategies for to-one associations that regular proxies struggle with.

With enhanced entities, Hibernate can defer accessing an association differently instead of having to place a subclass proxy in the field from the start.

### How is enhancement enabled?

The exact mechanism depends on Hibernate version and build tools. Some projects use the Hibernate Gradle/Maven plugin to enhance entities at build time; some environments use runtime enhancement if supported.

Conceptual configuration flow:

```text
Java entity source
        |
        v
Build / runtime enhancement (when configured)
        |
        v
Enhanced entity bytecode
        |
        v
Hibernate intercepts attribute access
        |
        v
Fetch data on demand per mapping
```

Do not copy a plugin configuration verbatim from documentation of another Hibernate generation without checking the version you use. Specific annotations that previously controlled lazy to-one behavior, such as older `@LazyToOne` configurations, may have changed or become unnecessary in newer versions.

**Key takeaway:** enhancement expands deferral capabilities—especially for inverse `@OneToOne` or hard-to-proxy models—yet **does not make every association unconditionally lazy** and does not eliminate the need for a transaction/Session when accessing unloaded data.

### When is enhancement not the sole answer?

If a screen definitely needs the customer's name for every order, deferring each customer and then accessing them sequentially can trigger N+1. In that case, a fetch join/projection query tailored to the use case is usually far more effective than trying to maximize laziness.

Enhancement is an **execution mechanism for fetch plans**, whereas choosing which data to load is an application **querying decision**.

## 9. Lazy to-one and N+1 queries

Lazy loading helps skip unneeded data, but accessing the same association across many entities can cause **N+1 queries**.

Example:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    order by o.id
    """, PurchaseOrder.class).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

Suppose there are 100 orders belonging to many distinct customers not yet in the persistence context/cache:

```text
1 query fetching 100 purchase_orders
+
up to 100 extra queries fetching individual customers
=
potentially close to 101 queries
```

If many orders point to the same customer, the Session-level identity map or cache can reduce the query count. Hence "N+1" is a risk pattern, not necessarily an exact count every time.

### Solution when the use case needs related data

Use a fetch join in JPQL:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    order by o.id
    """, PurchaseOrder.class).getResultList();
```

When both order and customer are needed, `join fetch` instructs Hibernate to fetch Customer along with the query, avoiding loading one customer per subsequent access.

If the association can be null and you still want orders without a customer, consider `left join fetch`:

```java
select o
from PurchaseOrder o
left join fetch o.customer
```

Choose inner or left join based on nullability semantics. `join fetch` should not be added to every association: over-fetching increases data transfer, SQL complexity, and memory usage.

### Entity graphs are also an option

When you need to customize a fetch plan without embedding many joins in JPQL:

```java
import jakarta.persistence.EntityGraph;

EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery("""
    select o from PurchaseOrder o
    order by o.id
    """, PurchaseOrder.class)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

Entity graphs let you specify associations to eager-load for a single query. How Hibernate executes it may be a join or appropriate secondary queries; **an entity graph specifies what data to load**, not a guarantee of a single SQL shape.

### DTO projections: reading only values needed for display

If a screen only needs the order code and customer name, a DTO projection can be more efficient and clearer than loading entities:

```java
List<OrderRow> rows = em.createQuery("""
    select new com.example.orders.OrderRow(
        o.id, o.referenceCode, c.name
    )
    from PurchaseOrder o
    join o.customer c
    """, OrderRow.class)
    .getResultList();
```

This example assumes `PurchaseOrder` has a `referenceCode` property and `OrderRow` is a DTO with a matching constructor. The query reads the required data without forcing code to go through proxies to fetch each customer name.

## 10. EAGER does not mean a single JOIN

A common misconception is that `EAGER` always retrieves every association via a join in the same SQL query. In reality, Hibernate can execute **secondary selects** to satisfy eager fetching when the primary query does not fetch-join.

Example:

```java
@ManyToOne // EAGER by default
private Customer customer;
```

Query:

```java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

This can generate SQL to fetch orders followed by SQL statements to fetch Customers so that eager associations are initialized before returning results. That can also cause N+1.

When controlling performance, do not rely on a single eager/lazy annotation. Identify the data actually needed for **each query**, then choose an appropriate join fetch, entity graph, projection, or batch fetching strategy.

## 11. Bytecode, proxies, and entity access in debuggers/logs

An entity may load lazily just fine, only for SQL to fire immediately afterward due to unintended actions.

### 11.1. `toString()` accessing associations

Risky example:

```java
@Override
public String toString() {
    return "Order: " + id
        + ", customer=" + customer.getName();
}
```

Every time `order` is logged, it may access `name` and initialize the proxy. If two entities' `toString()` methods call each other, recursion can also occur.

For entities, write `toString()` focusing on truly necessary simple fields; avoid traversing the entire object graph.

### 11.2. Lombok on entities

Example:

```java
@Data
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
```

Lombok's `@Data` can generate `toString()`, `equals()`, and `hashCode()` based on fields, causing lazy association access, reference cycles, or state-dependent equality changes. Do not automatically include lazy relationships in these methods.

You can use specialized Lombok annotations and exclude associations as needed, or write methods suited to your domain yourself.

### 11.3. JSON serialization

If a controller returns an entity directly:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder get(@PathVariable Long id) {
    return repository.findById(id);
}
```

The serializer can call `getCustomer()` and walk into Customer's getters. This can:

- Trigger unintended queries.
- Hit `LazyInitializationException` after the Session closes.
- Expose sensitive data or create object graph cycles in bidirectional associations.

For REST APIs, it is usually better to return DTOs built inside the service/transaction with clearly defined data. Do not just switch every relationship to eager to "fix" serializer errors.

### 11.4. Debuggers and logging

Some IDEs automatically evaluate properties, `toString()`, or expressions in the debugger window. When inspecting a lazy entity, that inspection can actually invoke Java methods and trigger SQL.

When counting queries, keep debug/logging actions under control. "Just viewing a variable" is not always side-effect-free.

## 12. Session, transactions, and `LazyInitializationException`

A lazy association normally loads when its real state is requested. For Hibernate to do that, data must be accessed within an appropriate persistence context.

Example of a method closing the Session too early:

```java
public PurchaseOrder findOrder(Long id) {
    try (Session session = sessionFactory.openSession()) {
        return session.find(PurchaseOrder.class, id);
    }
}

public String customerName(Long id) {
    PurchaseOrder order = findOrder(id);
    return order.getCustomer().getName();
    // If the association is still lazy, LazyInitializationException may be thrown.
}
```

The problem lies in resource boundaries: `findOrder` returns an entity detached from its Session, yet the caller still expects the ORM to query when accessing `customer`.

A cleaner approach is fetching the needed data within the transaction:

```java
@Transactional(readOnly = true)
public OrderView findOrderView(Long id) {
    PurchaseOrder order = em.createQuery("""
        select o from PurchaseOrder o
        join fetch o.customer
        where o.id = :id
        """, PurchaseOrder.class)
        .setParameter("id", id)
        .getSingleResult();

    return new OrderView(
        order.getId(),
        order.getCustomer().getName()
    );
}
```

The example above assumes a framework like Spring handles `@Transactional`, `PurchaseOrder`/`Customer` have corresponding getters, and `OrderView` is a DTO. For APIs returning a record that may not exist, add handling for `NoResultException` or use an equivalent API.

**Do not extend Session lifetimes just to let serializers query arbitrarily**. Designing explicit fetches for responses generally makes performance and data easier to control.

### Open Session in View (OSIV)

OSIV keeps the Session/persistence context active during view rendering or serialization, preventing some lazy accesses from failing immediately. However, it is an architectural choice with trade-offs:

- Queries can fire in the controller/view layer, outside designed business transaction boundaries.
- Total SQL count and N+1 issues become harder to control.
- Consistency boundaries across separate queries may not match expectations.

OSIV is not a requirement for Hibernate lazy loading. An application can disable OSIV and use projections/fetch plans inside transactions to return complete data.

## 13. Factors causing LAZY not to behave as expected

| Situation | Why might it load or query early? | How to handle |
|---|---|---|
| Forgetting `fetch = LAZY` on to-one | JPA default for `@ManyToOne`/`@OneToOne` is EAGER | Declare LAZY where appropriate and verify SQL |
| Optional `@OneToOne(mappedBy=...)` | Source row lacks FK; must check if target entity exists | Consider shared PK, ownership direction, enhancement, or dropping reverse navigation |
| Unproxyable target entity | `final`/constructor/method may restrict subclass proxies | Use proxy-friendly entities, or enhancement when supported |
| Query uses `JOIN FETCH`/entity graph | Fetch plan overrides the mapping's deferral intent | Only fetch relationships the use case actually needs |
| `toString`/serializer/mapper walks relation | Proxy getters are invoked | Use DTOs; avoid reading associations in utility methods |
| Fetching many sources then reading each relation | N+1 | Fetch join, projection, graph, or batch fetching |
| Session closes before access | Hibernate lacks context to initialize | Read needed data within transaction and return DTO |
| Mapping uses broken-FK ignore strategies like `@NotFound` | Hibernate may need to check target existence, forcing eager fetch | Maintain FK integrity and note fetch impact of custom annotations |
| Eager policies on related mappings | Loading target pulls in other eager relationships | Control fetch graphs and minimize eager chains |
| Cache already holds target entity | No SQL observed even before property access | Do not judge LAZY/EAGER from a single warm-cache run |

With Hibernate-specific `@NotFound`, handling references to non-existent rows typically has the side effect of **eagerly fetching** the associated relation. This is a good reason to favor real foreign keys and data integrity over trying to "tolerate" broken references in mappings.

## 14. Deferring a reference vs. deferring a basic field

`@ManyToOne(fetch = LAZY)` and `@OneToOne(fetch = LAZY)` control **associations**. A basic column like `String description` or `byte[] attachment` belongs to lazy basic attributes:

```java
@Basic(fetch = FetchType.LAZY)
@Lob
private byte[] attachment;
```

Lazy loading basic fields may require bytecode enhancement and has different semantics. Conditions for deferring a to-one association via proxy **do not apply directly** to a `byte[]` field. Thus distinguish:

- Lazy association: defers loading a **related entity**.
- Lazy basic attribute: defers loading **certain properties of the entity itself**.
- Lazy collection: defers loading a related **collection**, managed differently from to-one.

In this lesson, the focus is on constructing a reference to **another entity** without immediately loading that entity's full state.

## 15. Should every `@ManyToOne` be LAZY?

Declaring `LAZY` is a common choice to avoid unnecessary data loading by default. Yet the actual strategy depends on usage:

- When only displaying order details, you usually do not need the entire customer.
- When displaying orders **with customer names**, fetch that exact data in the query.
- When a list view only needs the customer ID, choose a projection selecting only the FK column or an appropriate mapping.
- When a business object graph always needs a specific association, design a corresponding fetch plan in the repository.

Optimization is not "never fetch customer"; optimization is **fetching only the needed data at the right time, with an acceptable number of queries**.

### Batch fetching when many lazy to-ones are needed

Hibernate has a batch fetching mechanism for uninitialized proxies/entities. When accessing one proxy, Hibernate can load multiple proxies of the same type in one query up to the configured batch size, reducing queries compared to naive N+1.

Hibernate-specific annotation example:

```java
import org.hibernate.annotations.BatchSize;

@Entity
@BatchSize(size = 20)
public class Customer {
    @Id
    private Long id;

    private String name;

    protected Customer() {}
}
```

Batch fetching **does not mean** always loading the entire graph in one query, nor does it replace fetch joins/projections in all cases. Effectiveness also depends on how many uninitialized proxies exist, configuration, and actual queries.

### Fetch join and pagination

Fetch-joining a to-one association generally causes less result-row multiplication than fetch-joining a collection, making it more suitable when paginating an order list with customers. Still, if fetching multiple relationships, joining complex queries, or altering cardinality, inspect the SQL and pagination on a real DB.

If fetch-joining collections alongside pagination, the risk of data bloat and in-memory pagination is much higher. Do not generalize to-one advice to all associations.

## 16. Purposeful `@OneToOne` mapping design

When a domain model includes a 1–1 entity pair, answer these questions before assuming an association will be lazy:

1. **Which table holds the foreign key?** The owning side can read the target ID from the source row more easily.
2. **Is the relationship optional?** If it may be absent, the inverse side might need to check for `null`.
3. **Can a shared primary key be used?** A shared PK supplies the related ID, though existence still needs to be addressed.
4. **Is bidirectional navigation truly necessary?** If not, dropping one mapping simplifies the model.
5. **How are Hibernate version and enhancement configured?** Do not predict lazy inverse one-to-one behavior from annotations alone.
6. **When will the use case access the target entity?** If always accessed, eager fetching may suit better than deferring and causing a secondary select.

For example, a system has `User` and `UserSettings` entities. If most operations only need the user, keep settings as a separate entity and **omit `User.settings`**. Query settings when needed:

```java
UserSettings settings = em.createQuery("""
    select s
    from UserSettings s
    where s.user.id = :userId
    """, UserSettings.class)
    .setParameter("userId", userId)
    .getSingleResult();
```

This design turns accessing settings into an **explicit query action**, avoiding reliance on Hibernate deducing inverse one-to-one state.

If settings must be created together with the user and use a shared primary key, bidirectional navigation may fit; in that case, choose the mapping and fetch strategy based on real invariants.

## 17. Cascade and orphan removal do not govern lazy loading

Another misconception is that `cascade = CascadeType.ALL` makes an association eager or guarantees Hibernate auto-fetches it. **Cascade** and **fetch** solve two different problems:

- **Cascade**: whether persistence operations like `PERSIST`, `MERGE`, `REMOVE` propagate to the related entity.
- **Fetch**: when retrieving the source entity, when is the related data loaded.

Example:

```java
@OneToOne(
    mappedBy = "account",
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private AccountProfile profile;
```

Here:

- `fetch = LAZY` requests deferring profile loading when possible.
- `cascade = ALL` determines propagation of corresponding lifecycle operations.
- `orphanRemoval = true` defines child deletion behavior when the relationship is broken per mapping semantics.

Do not infer that having cascade forces Hibernate to always load `profile` when reading `Account`. Conversely, when performing specific lifecycle operations, Hibernate may need to process or query the child to uphold semantics; that is behavior of the requested operation, not the definition of fetch mode.

## 18. Observing lazy to-one behavior meaningfully

To understand a mapping in an application, observe it in a transaction with controlled caching.

### Case 1: needing only the order

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
Long id = order.getId();
```

Expected behavior for a typical `@ManyToOne(fetch = LAZY)` mapping: no need to load Customer just to read Order's ID.

### Case 2: getting the customer reference

```java
Customer customer = order.getCustomer();
boolean initialized = Hibernate.isInitialized(customer);
```

If a lazy proxy is used and Customer is not yet in the persistence context/cache, `initialized` can be `false`. However, not every mapping or fetch plan behaves this way.

### Case 3: accessing real data

```java
String customerName = customer.getName();
```

If Customer is unloaded, Hibernate may run additional SQL. Distinguish queries triggered by accessing the association from secondary selects caused by eager fetch or inverse one-to-one existence checks.

### Case 4: fetching a list

```java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

If you continue looping through `order.getCustomer().getName()`, observe total SQL count and consider fetch joins/projections to avoid N+1.

**Note:** SQL logs do not necessarily show clearly whether queries hit caches or reuse prepared statements; real observations should account for Hibernate and database caching. One run with no SQL is insufficient proof that an association is always lazy; one SQL query also does not tell you which step triggered it without checking the call path.

## 19. Common misconceptions

**"`@ManyToOne` is lazy by default like `@OneToMany`."**  
Incorrect per Jakarta Persistence: to-one defaults to `EAGER`. To defer, declare `fetch = LAZY` intentionally.

**"`fetch = LAZY` guarantees no secondary `SELECT`."**  
Incorrect. SQL may still be needed due to inverse one-to-one, lack of proxy/enhancement, accessing the association, or another fetch plan.

**"A non-null proxy means the entire entity is loaded."**  
Incorrect. A proxy may know only the ID while real properties remain unloaded.

**"Calling `getCustomer()` always queries the database."**  
Incorrect for common proxy-based lazy loading: it can simply return a proxy. Subsequent getters or custom logic can initialize the proxy.

**"`optional = false` guarantees inverse `@OneToOne` is lazy."**  
There is no such guarantee. It provides requiredness metadata; Hibernate still needs enough info to identify the target and may rely on enhancement/key structure.

**"`@MapsId` itself guarantees the target object exists."**  
Incorrect. A shared ID allows deriving the identifier, yet does not prove the related row exists when the relationship is optional.

**"If you avoid `LazyInitializationException` with OSIV, performance is fine."**  
No. OSIV can let lazy SQL run in the view layer and mask N+1 issues. Choose fetch plans according to real needs.

**"Adding `@NotFound` for broken foreign keys keeps it lazy."**  
Hibernate typically needs to verify the reference and may force eager fetching. This also does not replace database integrity constraints.

**"Every single-valued entity relationship should be eager to reduce queries."**  
Incorrect. Eager fetching can load excess data or generate secondary selects. Lazy combined with use-case-designed queries generally controls cost better.

## 20. Selection workflow for each single-valued association

When adding a new association, proceed in order:

1. **Determine cardinality and ownership.** Is it `@ManyToOne` or `@OneToOne`? Which table holds the FK?
2. **Determine actual nullability.** Can the column be null? Does a 1–1 reverse relationship genuinely always exist?
3. **Declare appropriate fetch mode.** For associations not always needed, start with `LAZY` and evaluate the provider's ability to fulfill it.
4. **Check if the entity supports proxies/enhancement.** Avoid class structures that block lazy mechanisms; verify version if enhancement is needed.
5. **Identify what data each use case actually uses.** Write fetch joins/entity graphs or DTO projections when the target is definitely needed.
6. **Keep transaction/Session boundaries clear.** Do not return entities without required data prepared for serializers to access outside context.
7. **Observe SQL and query counts.** Watch for N+1, secondary selects, inverse one-to-one behavior, and cache effects.
8. **Drop unnecessary navigation.** Sometimes querying the related entity directly is simpler than forcing lazy inverse one-to-one.

### Summary table

| Mapping/scenario | Target ID available from source row? | Typical deferral capability |
|---|---|---|
| `@ManyToOne` on side holding non-null FK | Yes | Can create lazy proxy/reference when config supports it |
| `@ManyToOne` with null FK | No target | Returns `null`, no target entity loading needed |
| `@OneToOne` FK-owning side | Usually yes when FK is non-null | Similar to to-one owning side; depends on proxy/enhancement |
| `@OneToOne` inverse side, optional, FK on target table | Usually no | May need SELECT to check existence/ID; harder to make lazy |
| `@OneToOne` shared primary key | ID derivable from source PK | Helps defer, yet must still handle non-existent target cases |
| `JOIN FETCH`/fetch graph requesting load | Independent of proxy | Association is fetched per query |
| Lazy association after Session closes | Proxy may remain, yet lacks loading capability | Accessing unloaded data can fail |

**Conclusion:** deferred references in Hibernate are a coordination between **relationship metadata, known identifiers, proxy/bytecode enhancement mechanisms, fetch plans, and Session lifecycles**. With `@ManyToOne` or the owning side of `@OneToOne`, an available foreign key usually enables holding a lightweight reference without loading the target entity. On the inverse side of `@OneToOne`, particularly when optional, Hibernate may have to check whether the target exists. To avoid over-fetching and N+1 issues, pair `LAZY` mappings with queries tailored to each need instead of relying on an annotation alone.
