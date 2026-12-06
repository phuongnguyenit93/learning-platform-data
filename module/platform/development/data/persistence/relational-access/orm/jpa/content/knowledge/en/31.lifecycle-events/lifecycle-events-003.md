# Handling Events After an Entity Is Loaded in JPA

In Jakarta Persistence (JPA), an entity does not only go through `persist()`, `merge()`, `remove()`, and `flush()`. When JPA brings an entity's data into the **persistence context**, the application can also be notified via a **lifecycle callback**. For the moment *after an entity is loaded*, the key annotation is **`@PostLoad`**.

For example, a product management system stores `firstName` and `lastName` of the person in charge in the database, but when the entity is brought into memory, wants to compute a runtime-only field `displayName`:

~~~java
@Transient
private String displayName;

@PostLoad
private void afterLoad() {
    displayName = firstName + " " + lastName;
}
~~~

This is an appropriate use case because the callback only computes an **in-memory** value from loaded basic attributes, without running extra SQL or writing data to external systems.

However, several limits must be understood upfront:

- `@PostLoad` **does not mean "after every SELECT statement"** or "after every `find()` call".
- An entity already present in the **first-level cache** of the same `EntityManager` is typically returned without creating a new instance and without a new load cycle.
- An entity can be loaded from the **second-level cache** without a corresponding SQL SELECT; lifecycle events and SQL events are two different concepts.
- Callbacks are not the right place to call repositories, send HTTP requests, arbitrarily read LAZY associations, or emit business events.
- A `@Transient` value computed at `@PostLoad` **does not automatically update** whenever a setter changes the source fields later.

This lesson walks through **when JPA invokes `@PostLoad`**, declaring callbacks inside an entity and via `@EntityListeners`, combining with inheritance, fetch plans, transactions, and caching, appropriate and inappropriate use cases, and testing techniques on a real persistence context.

## 1. What is a lifecycle callback?

A lifecycle callback is a method invoked by the JPA provider at specified milestones in the entity lifecycle.

Common annotations:

| Annotation | Event milestone per JPA semantics |
| --- | --- |
| `@PrePersist` | Before a new entity is persisted |
| `@PostPersist` | After the persist/insert operation per lifecycle semantics |
| `@PreUpdate` | Before updating persistent state |
| `@PostUpdate` | After the corresponding update operation |
| `@PreRemove` | Before remove |
| `@PostRemove` | After the corresponding remove operation |
| **`@PostLoad`** | **After an entity has been loaded into the persistence context or refreshed** |

These annotations belong to `jakarta.persistence` in Jakarta Persistence 3.x; legacy JPA/Java EE projects may use the `javax.persistence` namespace.

### Why is it called a callback?

The application declares the method:

~~~java
@PostLoad
void initializeRuntimeState() {
    // ...
}
~~~

Yet it **does not invoke the method itself** on each load. The JPA provider coordinates the call at the corresponding lifecycle event. Therefore, the callback depends on how the entity is brought into or refreshed in the persistence context, not directly on how many lines of code call `find()`.

## 2. When does PostLoad occur?

A simplified diagram:

~~~text
EntityManager.find(Product.class, 10L)
                 |
                 v
     Managed Product#10 already present?
            /          \
          Yes           No
          |              |
          v              v
 Return managed    Provider fetches state
    instance       from DB or shared cache
                         |
                         v
                 Attach state to entity
                 in persistence context
                         |
                         v
                      @PostLoad
                         |
                         v
                  Return managed entity
~~~

This is a **mental model**, not a guarantee of a single internal algorithm across all providers.

Key points:

1. `@PostLoad` relates to the **lifecycle of the entity being loaded/refreshed**.
2. If the entity is already managed in the context, calling `find()` again typically just retrieves that same managed instance, **not a new load**.
3. The callback is invoked when the provider loads the entity within the specified scope, which can include loading from a shared cache.
4. An entity can be loaded by **traversing a relationship**, a query returning entities, or calling `refresh()`; not solely via direct `find()`.

### Do not confuse PostLoad with a SQL hook

Do not write:

~~~text
One SELECT -> exactly one @PostLoad.
No SELECT -> no @PostLoad.
~~~

SQL count, returned row count, managed entity count, and callback invocation count are distinct quantities.

## 3. A minimal readable example

Entity:

~~~java
package com.example.lifecycle;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.Transient;

@Entity
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String firstName;
    private String lastName;

    @Transient
    private String displayName;

    protected Customer() {
    }

    public Customer(String firstName, String lastName) {
        this.firstName = firstName;
        this.lastName = lastName;
        recomputeDisplayName();
    }

    @PostLoad
    private void afterLoad() {
        recomputeDisplayName();
    }

    private void recomputeDisplayName() {
        String first = firstName == null
            ? "" : firstName.trim();
        String last = lastName == null
            ? "" : lastName.trim();
        displayName = (first + " " + last).trim();
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

Usage example:

~~~java
EntityManager em = emf.createEntityManager();
try {
    Customer customer =
        em.find(Customer.class, customerId);

    System.out.println(customer.getDisplayName());
} finally {
    em.close();
}
~~~

When a Customer is loaded into the context and the callback runs, `displayName` is computed from the two persistent columns. Because the field is marked `@Transient`, it **is not a column managed by JPA in this mapping**.

### Why does the constructor also call `recomputeDisplayName`?

An entity newly created with:

~~~java
new Customer("An", "Nguyễn");
~~~

**has not been loaded from the database**, so `@PostLoad` has not run. Calling the helper from the constructor ensures the derived field also has a value on a new entity.

Do not make a use case depend entirely on the callback while forgetting other entity creation paths.

## 4. Signature rules for `@PostLoad` methods in an entity

A callback declared **directly in an entity or mapped superclass** typically takes the form:

~~~java
@PostLoad
private void onLoad() {
    // No parameters, returns void.
}
~~~

Important requirements for this style of callback method:

- Has a **return type of `void`**.
- **Takes no parameters** for callback methods declared directly in an entity.
- Must not be `static` or `final` under portable lifecycle callback rules.
- Can use visibility allowed by JPA, such as `private`, `protected`, or package-level.
- Is invoked by the provider, not needed as a public API for controllers/services.

Invalid example:

~~~java
@PostLoad
public String afterLoad() {
    return "Loaded"; // Invalid signature because it returns String.
}
~~~

Invalid example:

~~~java
@PostLoad
public void afterLoad(EntityManager em) {
    // Invalid signature for an in-entity callback.
}
~~~

### Why are private callbacks useful?

A callback is a lifecycle detail of the entity, not a public business operation. Making it `private` prevents external code from calling it arbitrarily while clearly separating its role from the service API.

## 5. How do in-entity callbacks and `EntityListener` differ?

Two common approaches:

**Approach A — Callback inside the entity:**

~~~java
@Entity
public class Product {

    @PostLoad
    private void postLoad() {
        // Directly accesses Product's fields.
    }
}
~~~

**Approach B — Separate listener class:**

~~~java
@Entity
@EntityListeners(ProductLoadListener.class)
public class Product {
    // ...
}
~~~

~~~java
public class ProductLoadListener {

    @PostLoad
    public void onLoad(Product product) {
        // Callback receives the entity being loaded.
    }
}
~~~

Signature differences:

| Declaration location | Callback form |
| --- | --- |
| Inside entity/mapped superclass | `void afterLoad()` |
| Inside entity listener class | `void afterLoad(Product product)` or suitable entity parameter form |

With a listener, the parameter represents **the entity receiving the lifecycle event**, whereas for a method inside the entity, `this` is that entity.

### Which approach to choose?

- In-entity callback: logic is very close to domain state, short, and does not need reuse across many entity types.
- Listener class: you want to separate responsibilities, share logic, or keep the entity leaner.

Not every project is forced to use a listener class for all `@PostLoad` callbacks.

## 6. Complete example with `@EntityListeners`

Product entity:

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
@EntityListeners(ProductLoadListener.class)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @Version
    private Long version;

    @Transient
    private String runtimeSummary;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }

    public Long getVersion() {
        return version;
    }

    public String getRuntimeSummary() {
        return runtimeSummary;
    }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid price");
        }
        price = nextPrice;
        rebuildRuntimeSummary();
    }

    void rebuildRuntimeSummary() {
        runtimeSummary =
            name + " | " + price.toPlainString()
            + " | " + (active ? "ACTIVE" : "INACTIVE");
    }
}
~~~

Listener:

~~~java
package com.example.shop;

import jakarta.persistence.PostLoad;

public class ProductLoadListener {

    public ProductLoadListener() {
    }

    @PostLoad
    public void afterLoad(Product product) {
        product.rebuildRuntimeSummary();
    }
}
~~~

When Product is loaded, the provider invokes the listener to compute `runtimeSummary`. The helper method is package-private so the listener in the same package can invoke it without exposing a public setter to clients.

### Why doesn't the listener call a repository?

The listener's purpose in this example is strictly **initializing derived transient state** from the entity's own data. It needs no EntityManager, JDBC, or HTTP. That keeps the callback easy to understand and free of transaction/service framework dependencies.

## 7. Can a listener be used for multiple entities?

A shared listener can be used if the entities conform to a suitable contract.

Interface:

~~~java
package com.example.lifecycle;

public interface RuntimeStateInitializable {
    void rebuildRuntimeState();
}
~~~

Listener:

~~~java
package com.example.lifecycle;

import jakarta.persistence.PostLoad;

public class RuntimeStateListener {

    @PostLoad
    public void onLoad(Object entity) {
        if (entity instanceof RuntimeStateInitializable target) {
            target.rebuildRuntimeState();
        }
    }
}
~~~

Entity:

~~~java
@Entity
@EntityListeners(RuntimeStateListener.class)
public class Product
        implements RuntimeStateInitializable {

    @Override
    public void rebuildRuntimeState() {
        // Compute pure transient data only.
    }
}
~~~

For listener callbacks, JPA allows signatures accepting an appropriate entity instance; for instance, `Object` can be used to build a general listener when needed, subject to the API version's rules.

### Trade-off

A generic listener reduces duplication, yet `instanceof` checks across dozens of entity types can easily become a hard-to-maintain "global hook". If entities have differing logic, specialized listeners or in-entity callbacks are usually clearer.

## 8. @PostLoad is invoked when `find()` loads an entity

Example:

~~~java
EntityManager em = emf.createEntityManager();

Product p = em.find(Product.class, 10L);
~~~

If Product#10 is not yet managed in `em`, the provider looks up the entity state according to the mapping, in the database or a suitable shared cache; when loading the entity, `@PostLoad` is called per lifecycle rules.

### What about the second `find()`?

~~~java
Product p1 = em.find(Product.class, 10L);
Product p2 = em.find(Product.class, 10L);

System.out.println(p1 == p2); // true
~~~

While Product remains managed, the second call typically returns the same instance. **Do not count two PostLoad invocations just because there are two `find` lines.**

### What happens after `clear()`?

~~~java
em.clear();
Product p3 = em.find(Product.class, 10L);
~~~

`clear()` detaches all managed instances from the context. The next load can create/bring a new managed instance into the context, triggering the load lifecycle callback.

However, `clear()` **does not clear the shared L2 cache** and can discard unflushed pending changes. Do not use `clear` merely to "make the callback run again" in a transaction that is modifying data.

## 9. @PostLoad and `EntityManager.refresh()`

JPA invokes `@PostLoad` for an entity that is **refreshed** according to lifecycle semantics.

Example:

~~~java
Product product = em.find(Product.class, 10L);

// After an appropriate event, want to reload persistent state:
em.refresh(product);
~~~

Conceptually:

~~~text
Managed entity
      |
      v
EntityManager.refresh(entity)
      |
      v
Reload persistent state per DB/provider rules
      |
      v
@PostLoad
      |
      v
Derived transient state is recomputed
~~~

### Refresh can overwrite unflushed changes

~~~java
product.changePrice(new BigDecimal("150000.00"));
em.refresh(product);
~~~

If `price` in the DB is still 100000, refresh may revert `price` back to the DB price, losing unflushed changes. `@PostLoad` runs to reflect the newly refreshed state, **not to rescue pending changes**.

### Refresh does not guarantee every transaction sees the latest commit

Database isolation, transaction snapshots, shared cache hints, replication, and provider configuration still apply. Simply having the callback run does not prove the entity holds "the newest version across the entire system".

## 10. Queries returning entities can also trigger PostLoad

Example:

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.active = true " +
        "ORDER BY p.id",
        Product.class)
    .setMaxResults(100)
    .getResultList();
~~~

Newly loaded Product entities entering the persistence context can receive `@PostLoad`.

### Does a query returning 100 rows guarantee 100 callbacks?

Do not equate SQL row count with callback count:

- Some entities may **already be managed** in the context.
- Queries with JOINs can repeat entity data for the same identity in SQL.
- Caches/backends can affect how state is retrieved.
- Pagination/fetch graphs make physical row counts differ from distinct entity counts.

What you should expect is that callbacks are tied to **each entity's load lifecycle**, not to each physical row in the ResultSet.

### What about queries returning DTOs?

~~~java
List<ProductRow> rows = em.createQuery(
        "SELECT NEW com.example.shop.ProductRow(" +
        "p.id, p.name, p.price) " +
        "FROM Product p",
        ProductRow.class)
    .getResultList();
~~~

If this is a constructor projection/scalar query that does not instantiate managed Product entities, there is no reason to expect `Product.@PostLoad` to run for each DTO. A DTO is not a lifecycle-managed entity.

## 11. LAZY associations and when related entities load

Suppose:

~~~java
@Entity
public class PurchaseOrder {
    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
~~~

When loading PurchaseOrder:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);
~~~

Customer may not be initialized yet. When code accesses:

~~~java
order.getCustomer().getDisplayName();
~~~

the provider may have to load Customer if it is not yet managed. When Customer is actually loaded per rules, `Customer.@PostLoad` can be invoked.

### Do not conclude loading Order automatically calls PostLoad on all relationships

PurchaseOrder's `@PostLoad` does not mean `customer`, `items`, `shippingAddress`, or the entire object graph has been loaded.

### Proxies and lazy initialization

If `getReference()` returns an uninitialized proxy, holding a Java reference **does not mean the entity's state has been loaded**. Callbacks generally correspond to when the provider materializes/initializes state. Details about proxies/enhancement and SQL timing can vary across providers.

Do not use callbacks as an API to force an entire LAZY graph to load immediately.

## 12. Do not read LAZY collections in `@PostLoad` without a very clear requirement

Example:

~~~java
@Entity
public class PurchaseOrder {

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;

    @PostLoad
    private void afterLoad() {
        // Avoid doing this:
        int count = lines.size();
    }
}
~~~

Risks:

- The callback can cause unwanted extra SQL.
- A query listing Orders can turn into **N+1 queries**.
- The provider may still be hydrating/fetching, leaving the graph in a state different from what the author assumed.
- The callback may be triggered in a use case that only wants to load the Order header.
- The cost of `lines.size()` becomes hidden from the service layer.

### Better alternatives

If you need the count of order lines:

- Query a DTO with `COUNT(line.id)`/`GROUP BY` as appropriate.
- Store a persistent derived counter maintained by business transactions if genuinely needed.
- Compute on demand when the caller requests it with an explicit fetch plan.
- Use a dedicated service/query instead of forcing every PostLoad to emit extra SQL.

**PostLoad should prioritize simple local state handling**, not silently expanding relationship queries.

## 13. N+1 queries caused by callbacks are a hard-to-spot trap

Suppose an admin page runs:

~~~java
List<Order> orders = orderRepository.findAll();
~~~

Expected SQL:

~~~text
1 SELECT orders
~~~

If each `Order.@PostLoad` reads a LAZY Customer:

~~~java
@PostLoad
private void buildLabel() {
    label = customer.getName() + "-" + orderCode;
}
~~~

then some providers/fetch plans may emit:

~~~text
1 SELECT orders
N SELECT customers (or secondary SELECTs)
~~~

### Solution

If the label needs `customer.name`:

~~~java
List<OrderLabel> results = em.createQuery(
        "SELECT NEW com.example.dto.OrderLabel(" +
        "o.id, o.orderCode, c.name) " +
        "FROM Order o JOIN o.customer c",
        OrderLabel.class)
    .getResultList();
~~~

Or request an appropriate entity graph/fetch join at the **specific use case**, rather than an implicit fetch inside a global callback.

### Key takeaway

A callback runs whenever many different queries load the entity. Adding logic that requires associations there can degrade performance across **all** queries, even those only reading a single entity field.

## 14. @PostLoad is not @PostConstruct

`@PostConstruct` is typically a lifecycle callback of a CDI/Spring-managed bean, not a standard JPA entity-load callback.

| Annotation | Mechanism | Timing |
| --- | --- | --- |
| `jakarta.persistence.PostLoad` | JPA | When an entity is loaded/refreshed per contract |
| `jakarta.annotation.PostConstruct` | Jakarta dependency injection/lifecycle | After a managed component is constructed and dependencies injected by the container |

Do not write:

~~~java
@PostConstruct
void initializeEntityAfterDbLoad() {
    // Not the standard way to receive a JPA load.
}
~~~

### Is an entity a Spring Bean?

A JPA entity is normally instantiated and managed by the provider under the persistence lifecycle, not as a singleton Spring service. Do not expect `@Autowired` or `@PostConstruct` on an entity to work like a Spring bean across all environments.

## 15. @PostLoad is not an event for data updates

Other events:

~~~text
@PrePersist -> @PostPersist
@PreUpdate  -> @PostUpdate
@PreRemove  -> @PostRemove
@PostLoad   -> after load/refresh
~~~

If a service modifies Product:

~~~java
Product product = em.find(Product.class, id);
product.changePrice(newPrice);
em.flush();
~~~

`changePrice()` does not mean JPA invokes `@PostLoad` again. The provider may call `@PreUpdate`/`@PostUpdate` when executing the corresponding update, which is a different lifecycle phase.

### Why does this matter?

If `runtimeSummary` is computed only inside `@PostLoad`:

~~~text
Load Product price=100 -> runtimeSummary = "...100"
changePrice(120)
runtimeSummary is still "...100" if the setter does not update it.
~~~

Solution: call the recomputation helper inside domain methods, or design a getter that computes directly rather than storing `@Transient` state that can go stale.

## 16. Compute derived fields in PostLoad or in a getter?

Two options:

**Option A — Cache the transient value on load:**

~~~java
@Transient
private String displayName;

@PostLoad
void afterLoad() {
    displayName = makeDisplayName(firstName, lastName);
}

public String getDisplayName() {
    return displayName;
}
~~~

**Option B — Compute directly:**

~~~java
public String getDisplayName() {
    return makeDisplayName(firstName, lastName);
}
~~~

### When to use B?

- The calculation is very lightweight.
- Source fields may be changed repeatedly by setters/domain methods.
- You do not want to synchronize derived transient state with persistent fields.
- The getter performs no I/O and the computation does not depend on changing system time.

### When is A useful?

- Constructing runtime state involves a noticeable step yet remains pure and deterministic.
- State needs to be prepared once whenever the object is hydrated/refreshed.
- There is a clear plan for newly created entities and for every post-load mutation.

You do not have to use `@PostLoad` for simple string concatenation if a computed getter is clearer.

## 17. JPA `@Transient` and Java `transient`

Inside an entity:

~~~java
@jakarta.persistence.Transient
private String formattedPrice;
~~~

JPA `@Transient` declares that the field/property is not mapped as a persistent attribute.

Java also has the keyword:

~~~java
private transient String formattedPrice;
~~~

Java `transient` mainly relates to Java object serialization and is also handled by JPA according to persistence mapping rules for transient fields under field access; however, JSON serialization systems follow their own rules.

### Clear convention

In lessons on the JPA lifecycle, use `jakarta.persistence.Transient` to state explicitly the intent **not to persist** the computed value.

### Does `@Transient` automatically hide a field from JSON responses?

Do not assume so. A serializer such as Jackson has its own annotation/JavaBean detection rules. To avoid exposing an internal value, use a DTO or configure serialization appropriately instead of treating `@Transient` as a security annotation.

## 18. Do not mutate persistent fields in `@PostLoad` as a habit

Risky example:

~~~java
@PostLoad
private void normalize() {
    name = name.trim();
}
~~~

If `name` is a persistent attribute, this action can make the entity dirty right upon load. Depending on provider/dirty checking, it may:

- Issue an unintended UPDATE.
- Increment `@Version` and create unnecessary optimistic conflicts.
- Trigger validation/audit hooks.
- Mutate database data while running a "read-only" query.
- Produce different behavior under read-only/flush modes.

### Better alternatives

If legacy data needs normalization:

- Use a data migration to clean the database.
- Normalize at input time using domain methods/validation.
- Use an `AttributeConverter` if it is a true mapping conversion.
- Create a derived `@Transient` field if only a display representation is needed.

**Loading an entity should not silently turn into a write operation.**

## 19. @PostLoad and dirty checking

Dirty checking is the mechanism by which a JPA provider detects changed persistent attributes on a managed entity to issue appropriate UPDATEs at flush/commit.

If the callback only modifies:

~~~java
@Transient
private boolean expiredForDisplay;
~~~

and leaves persistent fields/associations untouched, that is a much lower-risk operation:

~~~java
@PostLoad
void buildDerivedState() {
    expiredForDisplay =
        expiryDate != null
        && expiryDate.isBefore(fixedReferenceDate);
}
~~~

### What if "expired" depends on current time?

If `fixedReferenceDate` is actually the current date, the value computed at load will **become stale** as time passes. For example, if the entity is loaded before midnight and kept in a long-lived context, `expiredForDisplay` will not flip automatically after midnight.

In that case, consider:

~~~java
public boolean isExpired(Clock clock) {
    return expiryDate != null
        && expiryDate.isBefore(LocalDate.now(clock));
}
~~~

at the domain/service layer, or compute it in a DTO at request time.

### Criteria for derived transient fields

Prefer values computed **deterministically from persistent scalar attributes** without depending on continuously changing external information.

## 20. Why should you not call `EntityManager` inside a lifecycle callback?

An example to avoid:

~~~java
@PostLoad
private void loadMore() {
    Category category = entityManager.find(
        Category.class, categoryId);
    // ...
}
~~~

Problems:

- An entity should not depend directly on the EntityManager service.
- In portable lifecycle callbacks, JPA advises **not calling EntityManager/query operations, not arbitrarily accessing other entities, and not modifying relationships within the same persistence context**.
- The provider may be in the middle of a complex graph load; re-entrant queries can lead to unpredictable behavior.
- Callbacks are invoked implicitly across many entry points, making database I/O hard to control.
- Can create callback cycles between two entities.

### Alternative

If data from a repository is needed:

1. Have the service execute an explicit query.
2. Choose an appropriate fetch plan/DTO.
3. Call a pure domain method once all inputs are ready.
4. Keep transaction boundaries managed by the service.

**A callback is not a hidden service layer.**

## 21. Do not send HTTP requests or messages in `@PostLoad`

Bad example:

~~~java
@PostLoad
private void afterLoad() {
    httpClient.post("/audit", "Product loaded");
}
~~~

A query displaying 5,000 Products could fire 5,000 HTTP calls merely because the entities were materialized.

Risks:

- Performance/timeouts.
- Side effects executed when the transaction could roll back.
- Callbacks can occur from background queries, cache warm-up, or serialization flows.
- No clear event ID or idempotency.
- One user refreshing a page repeatedly fires multiple external events.

### If data-access auditing is required

Record access audits at the **API/service boundary** with the user, request ID, processing purpose, and proper security. That is an event for "who requested the data", not an object-load lifecycle event.

### If a domain event is required

Emit events when meaningful business operations complete, such as OrderConfirmed, not when `@PostLoad` fires. Use a transactional outbox or appropriate after-commit/idempotent mechanism if events must align with commits.

## 22. PostLoad is not the place for access control authorization

Unsafe example:

~~~java
@PostLoad
private void checkTenant() {
    if (!tenantId.equals(CurrentUser.tenantId())) {
        throw new SecurityException("Forbidden");
    }
}
~~~

Reasons:

- The callback may run in a background job with no HTTP user.
- Thread-local/current user context may be absent or untrusted.
- The query has already loaded unauthorized data into the persistence context before the callback fails.
- Relationships, caches, and other code paths can bypass the check.
- Once an entity is managed, calling `find()` again may not re-invoke PostLoad; not every access gets authorized.

### Proper approach

- Protect data at the query/service authorization boundary.
- Scope by tenant/owner/ACL per policy.
- Consider database Row Level Security where appropriate.
- Do not treat PostLoad as an access control system.

## 23. Can invariants be checked in `@PostLoad`?

Example:

~~~java
@PostLoad
private void checkInvariant() {
    if (price.signum() < 0) {
        throw new IllegalStateException(
            "Negative price in DB");
    }
}
~~~

This can cause an entity load to fail if the database contains corrupted data. However, if an application relies on callbacks for primary business validation, issues emerge:

- Every query reading the bad row fails to fetch the entity, even a job trying to repair the data.
- Validating on load does not prevent another writer from storing invalid values.
- Missing data may stem from migration or schema inconsistencies.
- Exceptions can affect the transaction and cause the entire query to fail.

### Use the right layer of responsibility

| Layer | Protection |
| --- | --- |
| API/request | Input validation |
| Domain method | Business invariants on state changes |
| `@PrePersist`/`@PreUpdate` | Validation hook before persistence operations if needed |
| Database | NOT NULL/CHECK/UNIQUE/FK constraints |
| `@PostLoad` | Derived state initialization, limited structural observation of loaded state |

PostLoad can be used for **detecting data corruption** in a controlled system, provided you accept the impact on all read paths.

## 24. What is the impact of an exception in `@PostLoad`?

A callback:

~~~java
@PostLoad
private void afterLoad() {
    if (name == null) {
        throw new IllegalStateException(
            "Product name missing");
    }
}
~~~

If the exception goes unhandled, the entity load operation may fail, and the transaction may be marked rollback-only depending on lifecycle/transaction contracts. Do not treat callback exceptions as mild warnings with no effect on the transaction.

### Do not swallow all errors

~~~java
@PostLoad
void afterLoad() {
    try {
        initializeSomething();
    } catch (Exception ignored) {
        // Entity is left half-initialized, yet the query succeeds.
    }
}
~~~

A silent callback leaving inconsistent state can cause harder-to-debug failures in higher layers.

### How to handle

- Keep callbacks small, pure, and unlikely to throw.
- Handle nulls and legacy data according to explicit rules.
- If a serious error occurs, let service error handling and the transaction boundary handle it properly.
- Do not use callbacks as retry points or open another transaction inside them.

## 25. Does `@PostLoad` run in a read-only transaction?

Spring example:

~~~java
@Transactional(readOnly = true)
public ProductView getProduct(long id) {
    Product p = em.find(Product.class, id);
    return ProductView.from(p);
}
~~~

When Product is loaded, `@PostLoad` is still an applicable lifecycle event. `readOnly=true` is not a mechanism to disable lifecycle callbacks.

### What `readOnly` does not guarantee

A read-only hint may influence flush mode or JDBC transaction read-only flags depending on Spring/provider, but it does not change the basic meaning of `@PostLoad`.

### Why should callbacks be pure?

Because entities can be loaded in **read-only** business flows. If a callback mutates persistent columns or invokes write services, it contradicts the read-only intent and risks provider-specific behavior.

## 26. PostLoad and the L1 cache

The persistence context preserves entity identity:

~~~java
Product p1 = em.find(Product.class, 10L);
Product p2 = em.find(Product.class, 10L);
~~~

With Product#10 managed in the same context:

~~~java
p1 == p2 // true
~~~

Therefore:

~~~text
first find  -> entity loaded -> PostLoad
second find -> entity already managed -> not a new load
~~~

### What about persisting a new entity?

~~~java
Product p = new Product(...);
em.persist(p);
~~~

This is the persist lifecycle, not load. **Do not expect `@PostLoad` to run for a newly persisted entity** just because it becomes managed.

### What about merge?

`em.merge(detached)` can create or reuse a managed instance and load state during merging as needed; which callbacks run depends on whether a managed entity is actually loaded. Do not use `merge` as a manual way to "trigger PostLoad".

## 27. PostLoad and the L2 shared cache

If a second-level entity cache is configured, a Product can be instantiated as a new managed instance from cached state.

~~~text
EntityManager A
    SELECT Product#10 from DB
    Store state in shared cache if allowed
    PostLoad for managed Product A

New EntityManager B
    L2 hit Product#10
    Create/hydrate managed Product B from L2 state
    PostLoad for managed Product B per load lifecycle
~~~

### Do not equate callbacks with SQL counts

A PostLoad invocation does not prove a SQL SELECT occurred; conversely, a single SQL SELECT can supply data for multiple entities or create no new managed instance if the context already holds the entity.

### What if the cache is stale?

If L2 holds stale Product state because an external writer did not invalidate the cache, the callback computes derived transient state from **whatever fields the provider supplies to the entity**. It does not verify the latest database version on its own.

Freshness must be protected via cache invalidation, transaction isolation, versioning/locking, or explicit refresh. **PostLoad is not a system-wide data freshness validator.**

## 28. Does `CacheRetrieveMode.BYPASS` make callbacks always run?

Example:

~~~java
Product p1 = em.find(Product.class, id);

Product p2 = em.find(
    Product.class,
    id,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
~~~

`CacheRetrieveMode.BYPASS` is intended to bypass the **shared entity cache** when loading as applicable. It **does not bypass the first-level identity map** if Product is already managed.

Therefore, retrieve BYPASS cannot be used to guarantee `@PostLoad` re-runs on every `find()` call.

### What if you want to recompute a derived field?

Do not force JPA to reload just to recompute a string or flag. Calling a domain helper or using a computed getter is cheaper and clearer.

If a DB refresh is genuinely needed, use `em.refresh(entity)` with proper transaction/consistency semantics; the callback during refresh serves the newly refreshed lifecycle state, not as a "business function re-runner".

## 29. `@PostLoad` in a mapped superclass

When multiple entities need a shared callback, it can be placed on a `@MappedSuperclass`.

~~~java
package com.example.lifecycle;

import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PostLoad;
import jakarta.persistence.Transient;

@MappedSuperclass
public abstract class VersionedDisplayBase {

    @Transient
    private String lifecycleFlag;

    @PostLoad
    protected void afterBaseLoad() {
        lifecycleFlag = "LOADED";
    }

    public String getLifecycleFlag() {
        return lifecycleFlag;
    }
}
~~~

Entity:

~~~java
@Entity
public class Product extends VersionedDisplayBase {
    // ...
}
~~~

### How is it invoked under inheritance?

JPA defines callback ordering rules across mapped superclasses, entity listeners, and entity callback methods. A superclass callback can participate in a subclass entity's lifecycle.

### Watch out for overriding

If a subclass overrides a callback method with the same signature, you must understand JPA and Java override/suppression rules. Do not assume both base and subclass run twice for the same signature.

A less confusing option is giving callbacks distinct names and verifying lifecycle order with your provider/tests when relying on order.

## 30. Ordering of entity listeners

Suppose:

~~~java
@Entity
@EntityListeners({
    AuditInitListener.class,
    SearchTextListener.class
})
public class Product {

    @PostLoad
    private void afterOwnLoad() {
        // ...
    }
}
~~~

JPA defines rules for invoking listeners at superclass, default, and entity-specific levels as well as entity callbacks. Within a list of listeners declared on the same entity, **declaration order is part of the ordering semantics** per the specification when applicable.

### Still, do not rely on order to "rescue" a weak design

If `SearchTextListener` only works when `AuditInitListener` has just assigned a transient field, the system has created **hidden coupling between callbacks**.

Prefer:

- Independent callbacks.
- Or a single listener/helper computing all related derived state.
- Or explicit steps called by a service/domain method when ordering dependencies matter.

### Default listeners

Persistence XML can configure default entity listeners. These listeners can run for many entities. Code loading a Product may be affected by a listener **not visible directly in Product's source**.

When debugging, check mapping XML and inheritance, not just annotations on the entity.

## 31. `@ExcludeSuperclassListeners` and `@ExcludeDefaultListeners`

JPA provides the annotations:

~~~java
@ExcludeSuperclassListeners
@ExcludeDefaultListeners
~~~

Their purpose is to control the application of **listener callbacks** inherited from superclasses or defined as default listeners within specification scope.

Illustrative example:

~~~java
@Entity
@ExcludeDefaultListeners
@EntityListeners(ProductLoadListener.class)
public class Product {
    // ...
}
~~~

### Distinguish "listeners" from "in-entity callback methods"

Do not interpret excluding default/superclass listeners as automatically removing every callback method declared on all mapped superclasses. JPA distinguishes entity-hierarchy callback methods from listener classes in ordering and exclusion rules.

### When are they needed?

An entity has special requirements that conflict with the persistence unit's default listener. Use exclusion annotations deliberately, document the reason, and test event invocation under the real mapping.

Do not reach for exclusion annotations as a first resort for an overly complex global listener; sometimes the listener itself needs redesigning.

## 32. Attribute access and callbacks

JPA has two ways of accessing persistent state:

- **Field access:** mapping annotations placed on fields.
- **Property access:** mapping annotations placed on getters.

### Field access

~~~java
@Id
private Long id;

@Column
private String name;
~~~

Callback:

~~~java
@PostLoad
private void afterLoad() {
    label = name == null ? "" : name.trim();
}
~~~

### Property access

~~~java
private Long id;

@Id
public Long getId() {
    return id;
}
~~~

The callback can still be a no-argument method:

~~~java
@PostLoad
private void afterLoad() {
    // Can use getters/fields of the entity itself.
}
~~~

### Distinguish mapping access from callback visibility

Whether JPA uses field access or property access **does not turn `@PostLoad` into a getter/setter hook**. Callbacks are a separate lifecycle mechanism.

### Avoid recursion

If `getDisplayName()` has a side effect modifying a mapped field and the callback calls that getter, unpredictable state can result. Keep derived getters/helpers pure.

## 33. Is data converted before the callback?

A persistent attribute can use `@Convert`:

~~~java
@Convert(converter = MoneyAmountConverter.class)
private MoneyAmount amount;
~~~

Mapping flow:

~~~text
Database column
    -> JDBC
    -> AttributeConverter/provider hydration
    -> Persistent Java field is populated
    -> @PostLoad can process mapped state
~~~

In a proper load lifecycle, the callback operates on **entity attributes in their mapped Java representation**.

### When to use a converter instead of PostLoad?

If the goal is converting a column string into a Java value object or encrypting/decrypting persistent data, `AttributeConverter` is usually the proper mapping responsibility.

If the goal is building a **runtime summary** combining multiple mapped attributes, `@PostLoad` or a computed getter may fit.

### Do not duplicate logic

Do not write both a converter and a PostLoad modifying the same persistent field in two different ways. That causes data to vary by load path and can affect dirty checking.

## 34. When are callbacks truly useful?

Some reasonable use cases:

**A. Initializing a derived transient flag from scalar fields**

~~~java
@Transient
private boolean requiresManualReview;

@PostLoad
private void deriveFlag() {
    requiresManualReview =
        totalAmount != null
        && totalAmount.compareTo(reviewThreshold) > 0;
}
~~~

If `reviewThreshold` is a persistent field or stable domain constant and the logic is recomputed when inputs change, this example is easy to manage.

**B. Rebuilding a simple non-persisted runtime structure**

~~~java
@Transient
private Set<String> normalizedTags;

@PostLoad
private void initializeTags() {
    normalizedTags = new HashSet<>();
    for (String tag : simpleTagValues) {
        normalizedTags.add(tag.toLowerCase(Locale.ROOT));
    }
}
~~~

This example is appropriate only if `simpleTagValues` is already present and **not a LAZY collection requiring another query** inside the callback.

**C. Building a small local read-only index/lookup**

An entity has a few scalar fields and needs a small transient map at runtime; the callback can rebuild the map after hydration. Do not use callbacks for large datasets or query-driven indexes.

## 35. When should `@PostLoad` NOT be used?

Do not use this callback as a default place to:

- Send emails/SMS/webhooks.
- Create new orders.
- Call payment gateways.
- Automatically UPDATE multiple rows.
- Check user permissions from request context.
- Fetch entire LAZY relationships.
- Run aggregation queries N times for N entities.
- Perform heavy network or ML model computations.
- Fetch configuration from a remote service.
- Attach an EntityManager to an entity.
- Warm an entire application cache without bounds.
- Retry optimistic/pessimistic transaction failures.

### Why?

PostLoad is invoked **implicitly** across many read paths and can occur inside read-only transactions or background processing. An uncontrolled side effect here can easily be multiplied, run in the wrong transaction scope, and hinder performance analysis.

**Use callbacks for small state initialization; use services for business workflows.**

## 36. Risks of dependency injection in listeners

Example:

~~~java
public class ProductLoadListener {

    @Inject
    ProductRepository repository;

    @PostLoad
    public void afterLoad(Product product) {
        repository.findSomething(...);
    }
}
~~~

There are two issues:

1. **Listener injection/lifecycle depends on the environment and how the provider integrates CDI/Spring**. A listener class used in plain Java SE JPA is not automatically a Spring/CDI bean with dependencies injected as expected.
2. **Repository calls inside lifecycle callbacks are non-portable/unsafe** and can lead to re-entrant loads, N+1 queries, or cycles.

### Recommended approach

Design stateless listeners with simple constructors and no I/O or service dependencies. If a business service is needed, let the application service invoke it after loading with explicit inputs.

In a Jakarta EE application with official CDI integration, listener injection may be supported per spec/environment. Still, **being allowed to inject does not make database queries inside callbacks a good architectural choice**.

## 37. Listeners should be stateless and thread-safe

A listener should not hold mutable per-entity state:

~~~java
public class BadListener {

    private Long lastLoadedId;

    @PostLoad
    public void afterLoad(Product p) {
        lastLoadedId = p.getId();
    }
}
~~~

Risks:

- Listener instance lifecycle may be managed and shared/instantiated by the container/provider in ways the author does not fully control.
- Multiple transactions/requests may execute concurrently.
- One entity's state can bleed into another entity's callback.

### Better pattern

~~~java
public class ProductLoadListener {

    @PostLoad
    public void afterLoad(Product p) {
        p.rebuildRuntimeSummary();
    }
}
~~~

No mutable fields in the listener. Any computed state resides on the corresponding entity and is declared transient.

## 38. `@PostLoad` and inheritance: a multi-level example

Suppose:

~~~java
@MappedSuperclass
public abstract class NamedRecord {

    @Transient
    private String normalizedName;

    @PostLoad
    protected void initializeNormalizedName() {
        normalizedName = normalizeName();
    }

    protected abstract String normalizeName();
}
~~~

~~~java
@Entity
public class Supplier extends NamedRecord {

    private String companyName;

    @Override
    protected String normalizeName() {
        return companyName == null
            ? "" : companyName.trim();
    }
}
~~~

When Supplier is loaded, the callback from the mapped superclass can compute `normalizedName` via the subclass-implemented method.

### Virtual dispatch risk

The superclass callback calls an overridable method on the subclass. If that method accesses uninitialized relationships or assumes other fields are ready in ways the provider does not guarantee, failures can happen.

### Cautious approach

Keep helpers based on simple scalar attributes. If logic differs significantly across subclasses, put callbacks on subclasses or specialized listeners instead of a complex generic callback in the superclass.

## 39. EntityGraph and PostLoad

JPA allows configuring fetch graphs and load graphs:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("customer");

Map<String, Object> hints =
    Map.of("jakarta.persistence.fetchgraph", graph);

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId, hints);
~~~

A fetch graph adjusts which attributes to fetch. **PostLoad is not the place that decides which graph is fetched**.

### Important limitation

Even when a graph includes an association, do not write callbacks relying on an exact sequence like "Customer always finishes PostLoad before Order PostLoad" unless the application contract is verified for your JPA/provider/mapping.

Providers may have different internal materialization/initialization points. If a computation requires both Order and Customer, the service should explicitly query/fetch both and compute when inputs are ready.

### Do not "fix lazy loading" with PostLoad

If an API throws `LazyInitializationException` after closing the EntityManager, the problem is the fetch plan or transaction boundary, not a "missing callback". Use an appropriate DTO, EntityGraph, or transactional service.

## 40. EntityListener vs. Spring `@EventListener`

The similar names can cause confusion:

~~~java
@EntityListeners(ProductLoadListener.class)
~~~

and:

~~~java
@org.springframework.context.event.EventListener
public void handle(ProductLoadedEvent event) { ... }
~~~

are two completely different mechanisms.

### JPA EntityListener

- Invoked by the JPA provider in the entity lifecycle per mapping.
- Can be triggered by load/refresh.
- Typically runs on the persistence operation call stack.
- Is not by default a domain event published to a message bus.

### Spring `@EventListener`

- Invoked by the Spring application context when the application publishes an application event.
- The publisher decides timing and payload.
- Can use `@TransactionalEventListener` when transaction-phase event handling is needed, with its own limitations.

**Do not use `@PostLoad` to simulate "emitting an event whenever someone views data"** if the real use case requires tracking user requests or business events with identity and idempotency.

## 41. A complete API flow: load entity and return DTO

DTO:

~~~java
package com.example.shop.api;

import java.math.BigDecimal;

public record ProductView(
    Long id,
    String name,
    BigDecimal price,
    String runtimeSummary,
    Long version
) {
}
~~~

Service:

~~~java
package com.example.shop;

import com.example.shop.api.ProductView;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public ProductView findById(long productId) {
        Product p = em.find(
            Product.class, productId);

        if (p == null) {
            throw new IllegalArgumentException(
                "Product does not exist");
        }

        return new ProductView(
            p.getId(),
            p.getName(),
            p.getPrice(),
            p.getRuntimeSummary(),
            p.getVersion()
        );
    }
}
~~~

When Product is loaded, the listener builds the runtime summary. The service converts the managed entity into a DTO **inside the transactional read boundary**, without returning the entity graph directly to the HTTP serializer.

### Why use a DTO?

- Exposes only data the user is authorized to view.
- Avoids lazy loading when the JSON serializer runs outside the transaction.
- Provides a stable contract for clients.
- Separates persistence logic from representation.

### Can we drop PostLoad and compute in the DTO directly?

Absolutely:

~~~java
return new ProductView(
    p.getId(), p.getName(), p.getPrice(),
    buildSummary(p), p.getVersion()
);
~~~

If the summary serves only one API, computing it in the DTO/service is usually easier to understand and has fewer global side effects than a callback running on every Product load.

## 42. `@PostLoad` in a RESOURCE_LOCAL transaction

Pure JPA example:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product =
        em.find(Product.class, productId);

    // If Product was loaded: @PostLoad has had
    // the chance to initialize runtimeSummary.
    String summary = product.getRuntimeSummary();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

### Does a callback strictly require an active transaction?

Do not attach a simplistic rule like "PostLoad only runs when `tx.begin()` is called" across all environments. Some read operations can load entities into a context without an active transaction under JPA/provider rules. However, if a callback needs a transaction in order to query or write, that is a sign of a **misplaced callback responsibility**.

### When using JTA/Spring

Do not call `em.getTransaction()` on a JTA-managed or Spring-managed transactional EntityManager. Transactions are owned by the container/manager; callbacks are still invoked by the provider during the load lifecycle.

## 43. Transaction errors and callback exceptions

Suppose `@PostLoad` throws an unchecked exception. The controller may see the error right at `find()` or during query materialization.

~~~text
Service @Transactional
    |
    +-- EntityManager.find()
             |
             +-- hydrate Product
             +-- invoke @PostLoad
                       |
                       +-- exception
    |
    +-- Transaction failure/rollback handling
~~~

### Should you catch it and continue in the same transaction?

Not by default. An exception from a lifecycle callback can cause the load operation to fail and mark the transaction rollback-only per contract. For business flows requiring integrity, rolling back and handling at the service/controller boundary is usually safer than trying to continue on a context in an uncertain state.

### Do not let logging "fix" errors

If a callback fails due to data corruption, do not catch-all and return a DTO with uninitialized state without a clear contract. Diagnose the cause and fix the data, mapping, or callback at the root.

## 44. Testing that the callback actually runs when an entity is loaded

A unit test:

~~~java
Product product = new Product(...);
product.rebuildRuntimeSummary();
~~~

only tests the helper; it **does not prove JPA invoked `@PostLoad`**.

An integration test should create a committed fixture and use a **fresh EntityManager** to load it.

Procedure:

~~~text
Phase 1:
  EM_A opens transaction
  persist Product
  commit
  close EM_A

Phase 2:
  Fresh EM_B
  find Product#ID
  assert runtimeSummary is initialized from persistent state
  close EM_B
~~~

### Why close EM_A?

If Product remains managed in EM_A after `persist()`, calling `find()` again may just return the managed instance and **will not trigger a load lifecycle**. When testing PostLoad, you must force the entity to hydrate into a fresh context.

## 45. Test skeleton with `EntityManagerFactory`

JUnit-style pseudocode:

~~~java
@Test
void postLoadInitializesRuntimeSummary() {

    Long productId = persistFixtureProduct(
        "Java Handbook",
        new BigDecimal("100000.00"));

    EntityManager em = emf.createEntityManager();
    try {
        Product loaded =
            em.find(Product.class, productId);

        assertNotNull(loaded);
        assertEquals(
            "Java Handbook | 100000.00 | ACTIVE",
            loaded.getRuntimeSummary());
    } finally {
        em.close();
    }
}
~~~

`persistFixtureProduct` is a test helper that creates a valid Product in its own transaction and commits, not a built-in JPA API. Expected formatting must match `BigDecimal.toPlainString()` and the fixture data.

### Additional checks worth verifying

- `runtimeSummary` is populated after loading from a fresh context.
- Database columns do not contain the transient field.
- A newly created, unloaded entity is properly initialized via constructor/domain methods.
- Updating `price` through a domain method does not leave `runtimeSummary` stale.

**This tests behavior; there is no need to count callback invocations if the use case does not depend on counts.**

## 46. Testing PostLoad on refresh

Fixture:

~~~text
Product#10:
  price = 100000
~~~

Flow:

1. EM_A loads Product#10; summary reflects price 100000.
2. A **different** transaction updates Product#10 to 120000 and commits.
3. EM_A calls `refresh(product)` under database isolation/transaction rules that allow observing the new commit.
4. Verify Product's price and summary update accordingly.

### Conceptual example

~~~java
Product product =
    em.find(Product.class, productId);

// Another writer has committed a new price.
em.refresh(product);

assertEquals(
    new BigDecimal("120000.00"),
    product.getPrice());

assertTrue(
    product.getRuntimeSummary().contains("120000.00"));
~~~

### Cautions

- If the active transaction holds an old snapshot, refresh may not see the new commit.
- If shared cache/provider settings differ, tests must specify appropriate fetch/cache hints.
- Do not modify Product without flushing before refresh and expect changes to be preserved.
- Do not share the same EntityManager between the external writer and reader when testing real concurrency.

## 47. Testing L1: calling `find()` twice in one context

A test checking identity:

~~~java
Product a = em.find(Product.class, productId);
Product b = em.find(Product.class, productId);

assertSame(a, b);
~~~

The goal is to prove **managed identity** is reused.

### Should you assert a callback count of exactly one?

If you want to observe behavior with the current provider, you can add test-only instrumentation to record callbacks. However, tests relying on a global counter can be noisy when fixture setup, auxiliary queries, or parallel tests run.

The lesson to learn is: **two `find` calls do not mean two load lifecycle events**.

### How to use a callback counter?

In an isolated test environment, a listener can record events into a thread-confined test recorder. Avoid static mutable counters in production entities, as they introduce side effects into callbacks and impede parallel testing.

## 48. Testing a separate entity listener

An entity using:

~~~java
@EntityListeners(ProductLoadListener.class)
public class Product {
    // ...
}
~~~

An integration test must verify that the listener is recognized by the provider from annotations/mappings and invoked when a Product is loaded.

### Do not only call the listener directly

~~~java
new ProductLoadListener().afterLoad(product);
~~~

only verifies the logic inside the method; **it does not verify that the `@EntityListeners` mapping works**.

### Tests should be separated

- Unit tests for pure helpers (fast, no DB).
- Integration tests for PostLoad wiring (real EntityManagerFactory).
- Integration tests for refresh/inheritance/cascades if business behavior depends on them.

## 49. Testing inheritance and callback order

If an entity has:

~~~java
@MappedSuperclass
abstract class BaseRecord {
    @PostLoad
    protected void baseLoad() { ... }
}
~~~

and:

~~~java
@Entity
@EntityListeners(MyListener.class)
class Product extends BaseRecord {
    @PostLoad
    private void productLoad() { ... }
}
~~~

load Product from the DB and inspect the state produced by each callback.

### If business behavior depends on order

A test can record invocation order in a test-only recorder, though you should evaluate whether the design can be simplified so it does not rely on fragmented initialization steps.

### Default listeners/XML

If the persistence unit configures default listeners via XML, add integration tests for them and their exclusion annotations. Reading Product's source alone is not enough to see the entire lifecycle pipeline.

## 50. Testing that no unintended extra SQL is emitted

A clean callback that only computes a derived scalar field normally **needs no extra SELECTs**.

Measurement test:

~~~text
SELECT Product list (100 entities)
  -> Product @PostLoad runs on load
  -> Does NOT emit 100 extra SELECT Category/OrderLines
~~~

### How to observe

- Enable SQL logging in the test environment.
- Use Hibernate Statistics if the project uses Hibernate.
- Measure query counts before/after adding the callback.
- Test both list queries and detail queries with varying fetch plans.

### Do not measure only the happy path

A callback may run fine when Product is found by PK yet trigger N+1 queries on a list query. Test **representative access patterns**, not just a single entity.

## 51. Keeping transient state synchronized when an entity changes after load

This is a common design mistake:

~~~java
@PostLoad
void afterLoad() {
    runtimeSummary = name + ":" + price;
}

void changePrice(BigDecimal newPrice) {
    price = newPrice;
}
~~~

After `changePrice()`, `runtimeSummary` still holds the old price.

### Approach A — Recompute inside mutations

~~~java
void changePrice(BigDecimal newPrice) {
    validatePrice(newPrice);
    price = newPrice;
    rebuildRuntimeSummary();
}
~~~

### Approach B — Computed getter

~~~java
public String getRuntimeSummary() {
    return name + ":" + price;
}
~~~

### Approach C — Derived value in DTO

~~~java
ProductView view = new ProductView(
    product.getId(),
    product.getName(),
    product.getPrice(),
    buildSummary(product),
    product.getVersion()
);
~~~

Choose based on the number of use cases and calculation cost. **`@PostLoad` does not automatically track and recompute transient values when fields become dirty.**

## 52. Does the callback always run after every `@PostUpdate`?

No. `@PostLoad` is a **load/refresh** event, while `@PostUpdate` is an update-related event.

~~~text
find Product
  -> PostLoad
changePrice
flush/commit
  -> PreUpdate / PostUpdate per lifecycle rules
No reason for PostLoad to run again automatically solely because of an update.
~~~

### Should you add `@PostUpdate` to recompute the summary?

If the goal is updating the transient summary right when a domain method modifies `price`, `@PostUpdate` can be **too late** (only running at flush/update) and also depends on whether the operation actually causes an update. A domain method or computed getter is a clearer solution.

### `@PostLoad` + `@PostUpdate` on one method?

JPA allows a method to bear multiple lifecycle annotations where compatible with the signature, though you must verify mapping/versioning and avoid designs relying on callback invocation on every setter. The focus of this lesson remains **handling post-load**, not shifting business logic into every lifecycle phase.

## 53. Bulk JPQL and native SQL do not trigger PostLoad on unloaded entities

Example:

~~~java
int count = em.createQuery(
        "UPDATE Product p " +
        "SET p.active = false " +
        "WHERE p.id = :id")
    .setParameter("id", productId)
    .executeUpdate();
~~~

This is a bulk update; JPA does not need to load the Product entity into the persistence context and invoke `@PostLoad` for each affected row.

Similarly:

~~~java
em.createNativeQuery(
    "UPDATE products SET active=false WHERE id=?")
  .setParameter(1, productId)
  .executeUpdate();
~~~

does not imply JPA loaded Product#10.

### State consequences

If a Product was already managed before the bulk UPDATE, it may retain old state and an old transient summary afterward. Design `refresh()`, `clear()`, or a fresh context per transaction semantics, rather than expecting bulk updates to call PostLoad to synchronize every entity.

## 54. JSON deserialization does not trigger `@PostLoad`

Controller receives JSON:

~~~json
{
  "id": 10,
  "name": "New Product",
  "price": 120000
}
~~~

If Jackson constructs a Java Product/DTO from JSON, that is not a JPA load lifecycle event.

### Why does this matter?

If an entity is constructed from an HTTP request and passed directly to `merge()`, transient fields populated only in `@PostLoad` will not have been built. More importantly, accepting entities directly from clients blurs authorization, versioning, and field-update semantics.

### Better approach

Accept a request DTO, validate it, load the managed entity via JPA, and invoke explicit domain methods. Do not depend on callbacks to repair state on objects created from JSON.

## 55. `@PostLoad` and serialization

When returning an entity directly as JSON:

~~~java
return productRepository.findById(id).orElseThrow();
~~~

the serializer may invoke getters—including getters of transient fields and LAZY relationships—after the transaction has closed.

### PostLoad does not solve lazy serialization

It does not mean the callback loaded the entire graph. Jackson can still throw `LazyInitializationException` or emit extra SQL if OSIV is open.

### Better approach

In the service:

1. Query data tailored to the use case.
2. Map to a DTO with explicit fields.
3. Avoid accidentally exposing associations or internal transient state.
4. End the transaction before returning the HTTP response per proper architecture.

**An entity callback does not replace API response design.**

## 56. Performance: the broader a callback's reach, the smaller it must be

A callback runs on an entity loaded from many places:

~~~text
Product detail page:      1 Product
Product list page:      100 Products
Nightly export:      50,000 Products
Data import compare: 200,000 Products
~~~

If each `@PostLoad` wastes 1 ms of unnecessary CPU:

~~~text
50,000 entities × 1 ms = 50 seconds of cumulative CPU
~~~

not even counting network/SQL if the callback performs I/O.

### Optimization principles

- Do not access repositories or remote services.
- Do not build huge object graphs.
- Do not format per user locale/timezone if the entity is shared across contexts.
- Do not run heavy data transformations when only a few use cases need them.
- Use DTO projections for batch/reporting when entity lifecycle is unnecessary.
- For simple derived values, a computed getter can be a good choice.

A small callback may seem harmless, yet an **implicitly** invoked callback carries costs harder to see than service code.

## 57. Thread-safety and EntityManager lifecycle

`EntityManager` is normally **not thread-safe**. A managed entity belongs to the active persistence context; do not share the same EntityManager across threads expecting stable callback behavior.

### Listeners should not store per-request state

Anti-pattern example:

~~~java
public class CounterListener {
    private int loadCount;

    @PostLoad
    void afterLoad(Object entity) {
        loadCount++;
    }
}
~~~

`loadCount` has no clear concurrency/lifecycle contract; the listener can be instantiated/shared by the provider or container differently from what you expect.

### If metrics are needed

Measure SQL/cache/entity load statistics via instrumentation at the provider/observability layer. If custom load metrics are strictly required, consider the service boundary and test concurrency/privacy instead of putting arbitrary mutable counters on production listeners.

## 58. Troubleshooting: PostLoad does not run

Possible causes:

| Symptom | Cause to check |
| --- | --- |
| `new Product()` does not run callback | Constructor is not a JPA load |
| `persist(product)` does not run PostLoad | Persist is a different lifecycle phase |
| Second `find()` does not run it again | Product is already managed in L1 |
| DTO query does not call Product PostLoad | Does not load managed Products |
| Entity listener is not called | Missing/wrong class/mapping in `@EntityListeners` |
| Callback method in entity has a parameter | Invalid signature |
| Listener method lacks proper entity param | Invalid signature or mapping |
| Callback is static/final or wrong return type | Non-portable/invalid |
| Default listener does not run | Exclusion annotation or XML mapping |
| Superclass listener does not run | Inheritance/exclusion/override rules |
| Cache USE loads without showing SELECT | L2 hit; does not prove callback didn't run |
| `getReference()` produces no immediate SQL/callback | Proxy not yet initialized |
| Bulk JPQL UPDATE does not invoke callback | Does not load entities per row |
| Product detached from JSON lacks callback | Not a JPA load |
| Refresh does not reflect new price | Isolation/cache/DB routing or pending state |
| Callback calls LAZY collection and errors | Improper graph access |
| Callback causes unintended UPDATE | Mutated persistent mapped attributes |
| Runtime summary is wrong after setter | Derived transient value not recomputed |
| Callback error fails the query | Exception propagation/transaction |

### Step-by-step diagnosis

1. Confirm the instance was actually **loaded into a persistence context by JPA**.
2. Confirm `@PostLoad` or `@EntityListeners` is mapped on the right class/method.
3. Check the first-level cache and whether the entity was already managed.
4. Check whether the entity was constructed from a DTO/JSON/constructor instead of loaded.
5. Inspect mapped superclasses, default listeners, and exclusions.
6. Run an integration test with a real `EntityManagerFactory`.
7. Measure SQL/cache behavior if the issue appears performance-related.

## 59. Process for designing a PostLoad callback

Before adding `@PostLoad`:

1. Identify the **runtime value** to initialize after load.
2. Check whether a computed getter or DTO mapping would be clearer.
3. Use only mapped scalar attributes guaranteed to be available per contract.
4. Keep the callback **pure, deterministic, fast, and I/O-free**.
5. Mark derived fields `@Transient` if they should not be persisted.
6. Ensure constructors creating new entities also initialize them properly.
7. Ensure all domain mutations capable of changing inputs update derived state.
8. Do not depend on HTTP user/session, external services, or repositories.
9. Do not use callbacks to authorize or emit business events.
10. If using a listener, keep it stateless with the right signature.
11. If using inheritance, understand default/superclass listener ordering and exclusions.
12. Test loading in a fresh EntityManager, refreshing, and list queries with LAZY relationships.
13. Measure query counts to detect N+1/hidden work.
14. Document behavior when state is cached and when the entity is already managed.

### Decision diagram

~~~text
Is there data to compute after the entity is loaded?
                     |
                     v
Does it serve only one API/DTO?
        |                      |
       Yes                     No
        |                      |
        v                      v
 Compute in DTO          Need to store runtime state
 projection/service?     inside the entity?
                               |
                      +--------+--------+
                     No                 Yes
                      |                  |
                      v                  v
                Computed getter   Uses only scalar fields
                                  and fast/pure computation?
                                          |
                                +---------+---------+
                               No                  Yes
                                |                   |
                                v                   v
                       Move to explicit       @Transient field
                       service/query          + @PostLoad
                                                  |
                                                  v
                                        Constructor + domain methods
                                        must also keep state consistent
~~~

## 60. Practice exercises

### Exercise 1 — Identifying the lifecycle event

When the JPA provider loads a Product into the persistence context for the first time, which annotation runs processing right after that event?

**Hint:** `@PostLoad`.

### Exercise 2 — Method signature

Inside an entity, is the following method valid or invalid?

~~~java
@PostLoad
public Product afterLoad(EntityManager em) {
    return this;
}
~~~

**Hint:** invalid; an entity callback requires `void`, no parameters, and no EM parameter.

### Exercise 3 — Listener class

With `@EntityListeners(ProductLoadListener.class)`, what parameter does the listener method normally accept?

**Hint:** the entity instance receiving the event, e.g., `void afterLoad(Product product)`.

### Exercise 4 — Two finds

`em.find(Product.class, 10L)` is called twice on the same EntityManager. Is PostLoad guaranteed to run twice?

**Hint:** no; the L1 identity map usually returns the same managed entity.

### Exercise 5 — Cache

No SQL SELECT occurs when calling `find`, yet a new managed Product is produced. Can PostLoad be involved?

**Hint:** yes; the entity may have been hydrated from a shared cache.

### Exercise 6 — Refresh

How does `em.refresh(product)` relate to PostLoad?

**Hint:** refresh is a lifecycle event after which PostLoad is called per JPA semantics.

### Exercise 7 — Pending changes

Modify `price` in an entity without flushing, then call `refresh`. What may happen?

**Hint:** refresh can overwrite unflushed changes with DB state.

### Exercise 8 — DTO projection

A JPQL constructor projection returns only `ProductDto`; must `Product.@PostLoad` run for each DTO?

**Hint:** no; no corresponding managed Product is loaded.

### Exercise 9 — Constructor

Why can't a newly `new`'d entity depend on `@PostLoad` to build `displayName`?

**Hint:** no JPA load event has occurred; constructors/domain methods must initialize it.

### Exercise 10 — Stale derived state

PostLoad builds `summary = name + price`, then a setter changes `price`. Does `summary` update automatically?

**Hint:** no; recompute inside the domain method or use a computed getter.

### Exercise 11 — Lazy association

A PostLoad calls `order.getLines().size()` across 1,000 Orders. What is the risk?

**Hint:** N+1/hidden SQL and graph-loading side effects.

### Exercise 12 — Service call

Should you inject a repository and query Categories from Product's PostLoad?

**Hint:** not a portable/simple design; move queries to services/fetch plans.

### Exercise 13 — Security

Can PostLoad checking `CurrentUser.tenantId()` serve as complete authorization?

**Hint:** no; it does not run on every access and depends on request context.

### Exercise 14 — External HTTP

Why can sending a webhook inside `@PostLoad` generate 1,000 unintended requests?

**Hint:** the callback is invoked as many entities are materialized from a single query.

### Exercise 15 — Persistent field mutation

What is the risk of PostLoad calling `name = name.trim()` on a persistent field?

**Hint:** unintended dirty checking, UPDATEs, and version increments.

### Exercise 16 — Transient vs. JSON

Does a field annotated with `@Transient` definitely stay absent from JSON responses?

**Hint:** no; JPA mapping and JSON serializers are separate mechanisms.

### Exercise 17 — Inheritance

Can a callback in a `@MappedSuperclass` participate in the load event of a subclass entity?

**Hint:** yes; you must understand override and ordering rules.

### Exercise 18 — Exclusion annotations

What do `@ExcludeDefaultListeners` and `@ExcludeSuperclassListeners` control?

**Hint:** application of default/superclass listeners per lifecycle rules; they do not simply remove every callback method.

### Exercise 19 — Read-only transaction

An entity is loaded in `@Transactional(readOnly=true)`. Is PostLoad guaranteed to be disabled?

**Hint:** no; read-only does not automatically disable lifecycle callbacks.

### Exercise 20 — `@PostConstruct`

Is `@PostConstruct` from Spring/CDI beans a JPA entity load event?

**Hint:** no; use `jakarta.persistence.PostLoad` for the JPA entity lifecycle.

### Exercise 21 — Bulk UPDATE

A JPQL bulk UPDATE changes prices for 500 Products. Must PostLoad run for those 500 rows?

**Hint:** no; bulk updates do not load entities per row.

### Exercise 22 — Mapped field conversion

When simply converting a column code into a corresponding value object, should you prefer `AttributeConverter` or PostLoad?

**Hint:** `AttributeConverter` is the right mapping responsibility.

### Exercise 23 — Business event

An order is loaded on an admin screen. Should PostLoad emit an `OrderConfirmed` event?

**Hint:** no; loading is not a confirmation action.

### Exercise 24 — Integration test

Why close the EntityManager after persisting a fixture and open a fresh context to test PostLoad?

**Hint:** the persisted entity remains managed in the old context, so `find` may return the old instance immediately.

### Exercise 25 — L1 and L2

Does calling `CacheRetrieveMode.BYPASS` a second time in the same EntityManager guarantee PostLoad runs again?

**Hint:** no; BYPASS primarily applies to L2, not bypassing L1.

### Exercise 26 — Callback exception

A callback throws an unchecked exception during load. Can you just log a warning and assume the transaction is still healthy?

**Hint:** no; the load may fail or the transaction become rollback-only, requiring proper boundary handling.

### Exercise 27 — Performance

A callback takes 2 ms of CPU and 50,000 entities are loaded in an export. What is the total callback cost?

**Hint:** 100 seconds of cumulative CPU, before I/O or overhead.

### Exercise 28 — Test count

Why can asserting a callback counter from a single query lead to wrong conclusions?

**Hint:** entities may already be managed, JOIN rows duplicate, and L2/caches/fixtures affect counts.

### Exercise 29 — EntityGraph

Does `@PostLoad` guarantee all LAZY associations have loaded before the callback runs?

**Hint:** no; use fetch plans/service logic when the graph is needed.

### Exercise 30 — Architectural decision

A Product needs to display `name + price` at only one endpoint. Is PostLoad strictly necessary?

**Hint:** no; a computed getter or DTO mapper may be clearer.

## 61. Quick reference table

| Question | Rule |
| --- | --- |
| What is the hook after JPA loads an entity? | `@PostLoad` |
| Which package does it belong to? | `jakarta.persistence` (Jakarta Persistence 3.x) |
| Entity callback signature? | `void method()` |
| Listener callback signature? | `void method(EntityType entity)` |
| Allowed in a mapped superclass? | Yes, per lifecycle inheritance rules |
| Entity already managed, `find` again? | Usually does not trigger a new load/callback |
| Load from second-level cache? | May trigger PostLoad even without a SQL SELECT |
| `EntityManager.refresh()`? | Reloads managed entity; PostLoad runs per lifecycle rules |
| Does callback run on `new Entity()`? | No |
| Does callback run just from `persist()`? | No, that is a different phase |
| JPQL DTO projection? | Does not load managed entities / does not require PostLoad by default |
| `getReference()`? | Proxy reference may not have loaded state yet |
| Should you query inside the callback? | Avoid for portability; risks N+1 and re-entrancy |
| Should you mutate persistent fields? | Avoid so you do not cause unintended dirty/updates |
| Non-persisted derived state? | `@Transient` |
| Does derived state auto-update after setters? | No; recompute or use a computed getter |
| Is `@PostConstruct` equivalent? | No |
| What is `@EntityListeners` for? | Separating callbacks into a listener class |
| Should listeners hold mutable state? | No, keep them stateless |
| Is the callback an authorization hook? | No |
| Is the callback a business event? | No |
| Should callbacks send HTTP/emails? | Avoid |
| Exception in callback? | Can fail the load/transaction |
| Does L1 `clear` give PostLoad a chance to run again? | Yes on reload, though `clear` has other side effects |
| Does L2 BYPASS force reloading a managed entity? | No |
| Proper test? | Persist fixture, fresh EntityManager, perform real load |
| Performance? | Keep callback small, no I/O or lazy graph traversal |

## Conclusion

**`@PostLoad` is JPA's standard callback for handling events after an entity is loaded into a persistence context or refreshed.** Callbacks can reside directly in an entity/mapped superclass or in a class registered via `@EntityListeners`. It is best suited for **initializing a small amount of pure `@Transient` state determinable from loaded persistent attributes**.

Keep in mind that **load lifecycle differs from Java method calls and differs from SQL SELECT**. An `EntityManager` maintains a first-level identity map; an already-managed entity may be returned without triggering a new load. A provider can also serve state from a shared cache; conversely, a DTO query or bulk update does not necessarily produce managed entities. On `refresh()`, JPA may invoke PostLoad again while replacing in-memory persistent state according to database and transaction visibility.

**Avoid turning PostLoad into a hidden service**: do not query repositories, traverse LAZY graphs arbitrarily, send notifications, enforce access authorization, or mutate persistent columns simply because an entity was read. If derived state must update alongside setters, recompute it via domain methods or computed getters; if it serves only an API response, a DTO mapper is usually clearer. Finally, test with **a real EntityManager, fresh contexts, and representative fetch patterns** to verify event wiring, refresh behavior, and SQL cost.

The practical rule is to **use `@PostLoad` for small, deterministic runtime state initialization, use transactions/services for business logic, and use queries/DTOs/fetch plans for specific data needs**. That boundary keeps lifecycle callbacks helpful without silently altering consistency or performance at the persistence layer.
