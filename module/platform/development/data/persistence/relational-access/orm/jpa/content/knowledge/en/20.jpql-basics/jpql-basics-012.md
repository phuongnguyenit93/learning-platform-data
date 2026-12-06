# Applying Query Hints and Verifying Support in JPQL

When writing queries with the Java Persistence API (JPA), most applications start with JPQL and parameters:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.status = :status ORDER BY o.createdAt DESC",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
~~~

This query describes **what data to fetch**, without specifying operational requirements: how long the query should be allowed to run, whether records should be locked, whether caches should be affected, or which associations should be preloaded to avoid extra queries. JPA lets you pass **query hints** to guide the provider on such concerns.

For example, to request a maximum query execution time of roughly three seconds:

~~~java
TypedQuery<PurchaseOrder> query = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setHint("jakarta.persistence.query.timeout", 3000);

List<PurchaseOrder> orders = query.getResultList();
~~~

The subtlety lies in the word **"request"**: a hint is not a SQL directive guaranteed to behave identically across every provider and database. Some hints belong to the Jakarta Persistence standard; others exist only in Hibernate, EclipseLink, or another provider. Unrecognized hints are often ignored silently, and even standard hints can be constrained by driver and database capabilities.

This lesson explains how to apply hints in JPQL, select the right hint, distinguish standard hints from provider-specific ones, and **verify support through documentation, APIs, and actual observation** rather than relying on the fact that `setHint()` did not throw an exception.

## 1. Where Do Query Hints Fit in the JPA Query Lifecycle?

A JPA query can be viewed across three layers:

~~~text
         APPLICATION
              |
              | JPQL:
              | SELECT o FROM PurchaseOrder o
              | WHERE o.status = :status
              |
              | Parameters:
              | status = PAID
              |
              | Hints:
              | query.timeout = 3000
              | fetchgraph = ...
              v
       JPA PROVIDER
       (Hibernate, EclipseLink, ...)
              |
              | Translate JPQL to SQL
              | Build entity loading plan
              | Configure JDBC statement/cache/locking
              v
       JDBC + DATABASE
              |
              | SQL, indexes, locks, timeout
              v
           RESULT
~~~

**JPQL** describes the objects and data criteria to query. **Query hints** supply auxiliary guidance so the provider decides how to execute the query within supported limits.

Example:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.customer.id = :customerId",
    PurchaseOrder.class
);

query.setParameter("customerId", customerId);
query.setMaxResults(50);
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

Here:

- `setParameter(...)` supplies values for JPQL predicates.
- `setMaxResults(50)` is a **standard pagination/result-limit API**, not a query hint.
- `setHint(...)` passes a hint name and value to the provider.
- `getResultList()` is one of the methods that executes the query.
- The EntityManager/persistence context manages returned entities per JPA rules.
- Transactions, isolation, flush mode, and locking have their own effects and cannot be completely replaced by hints.

### 1.1. Hints Differ from `WHERE` Predicates

A common misconception:

> "I set a timeout hint so I won't have to optimize the SQL."

False. A timeout hint does not replace proper `WHERE` predicates, indexes, result limits, or relationship design. If a query scans millions of rows due to missing filters, a timeout only helps the application detect the problem sooner in some environments; it never makes the query efficient.

### 1.2. Hints Differ from Query Parameters

A JPQL parameter:

~~~java
query.setParameter("status", OrderStatus.PAID);
~~~

binds data into the `:status` expression. A hint:

~~~java
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

is not a parameter inside `WHERE`; it guides provider execution. Naming a hint like a parameter does not cause JPA to bind a query parameter either.

### 1.3. Hints Differ from Dedicated Standard Options

Not every query configuration option belongs inside `setHint`.

| Need | JPA API to Check First |
|---|---|
| Bind parameter | `setParameter(...)` |
| Limit row count | `setMaxResults(...)` |
| Skip leading rows | `setFirstResult(...)` |
| Request lock mode | `setLockMode(...)` |
| Set query-specific flush mode | `setFlushMode(...)` |
| Request provider timeout | `setHint("jakarta.persistence.query.timeout", ...)` |
| Guide cache behavior | Appropriate `jakarta.persistence.cache.*` hints |
| Guide fetch graph | `jakarta.persistence.fetchgraph` / `loadgraph` |
| Hibernate-specific fetch size or query-result cache | Hints/options provided by Hibernate |

Prefer the dedicated standard API whenever one exists. Query hints are an extension mechanism, not a replacement for every `Query` option.

## 2. Mechanism of `Query.setHint(...)` and `TypedQuery.setHint(...)`

JPA defines the interfaces:

~~~java
jakarta.persistence.Query
jakarta.persistence.TypedQuery<T>
~~~

Both support setting hints. Example:

~~~java
Query query = em.createQuery(
    "SELECT o.id FROM PurchaseOrder o"
);

query.setHint("jakarta.persistence.query.timeout", 2500);
~~~

Or on a typed query:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint("jakarta.persistence.query.timeout", 2500);
~~~

The `setHint` signature is:

~~~java
query.setHint(String hintName, Object value);
~~~

The **hint name** is typically a dot-separated namespaced string; the **value** may be an `Integer`, enum, `EntityGraph`, or a provider-defined type.

Distinguish:

~~~java
// Numeric value (Integer), runtime API style:
query.setHint("jakarta.persistence.query.timeout", 2500);
~~~

from the `@QueryHint` annotation, where `value` is a **`String`**:

~~~java
@QueryHint(
    name = "jakarta.persistence.query.timeout",
    value = "2500"
)
~~~

Do not assume every hint accepts an arbitrary string or that all providers convert every type identically.

### 2.1. `setHint` Returns the Same Query for Chaining

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .setHint("jakarta.persistence.query.timeout", 3000)
    .setMaxResults(100)
    .getResultList();
~~~

Method chaining is convenient for short examples. For queries with many options, separating out a `TypedQuery` variable and explaining constant names makes inspection and debugging easier.

### 2.2. A Hint Applies Only to the Configured Query Instance

~~~java
TypedQuery<PurchaseOrder> first = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);
first.setHint("jakarta.persistence.query.timeout", 1000);

TypedQuery<PurchaseOrder> second = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);
~~~

Do not assume `second` inherits the 1000 ms timeout just because `first` set that hint. Two separate `Query` instances maintain independent configurations unless a provider or environment configures corresponding defaults.

### 2.3. Configuration Timing

Set all parameters, limits, and hints **before** calling an execution method such as:

~~~java
getResultList()
getSingleResult()
getResultStream()
executeUpdate()
~~~

Do not expect changing a hint after fetching results to retroactively alter SQL that already ran. If you want to re-run a query with different settings, configure the appropriate `Query` instance and keep persistence context impacts in mind.

## 3. Standard Hints vs. Provider-Specific Hints

### 3.1. Standard Jakarta Persistence Hints

Depending on the Jakarta Persistence version, common standard hints include:

| Hint | Purpose | Typical Value |
|---|---|---|
| `jakarta.persistence.query.timeout` | Request query execution time limit | `Integer`, in milliseconds |
| `jakarta.persistence.lock.timeout` | Request timeout when waiting for pessimistic locks | `Integer`, in milliseconds |
| `jakarta.persistence.cache.retrieveMode` | Control reading entities from the second-level cache | `CacheRetrieveMode` |
| `jakarta.persistence.cache.storeMode` | Control storing/refreshing cache entries | `CacheStoreMode` |
| `jakarta.persistence.fetchgraph` | Apply an entity graph with fetch-graph semantics | `EntityGraph<?>` |
| `jakarta.persistence.loadgraph` | Apply an entity graph with load-graph semantics | `EntityGraph<?>` |
| `jakarta.persistence.lock.scope` | Request pessimistic lock scope | `PessimisticLockScope` |

These hints live in the `jakarta.persistence` namespace. Older JPA projects may use the `javax.persistence` namespace; **do not mix the two namespaces** once an application has migrated to Jakarta Persistence.

### 3.2. Provider-Specific Hints

Examples of provider-specific needs:

- Setting an explicit JDBC fetch size.
- Marking whether a query's result list can be cached.
- Marking queried entities as read-only via a provider mechanism.
- Attaching SQL comments for tracing.
- Selecting provider-specific batch fetching options.
- Passing database-specific SQL optimizer hints.

These features are not necessarily part of the portable JPA API. When using Hibernate, prefer constants provided by Hibernate instead of memorizing strings that may change across versions.

Example using a Hibernate version supporting these constants:

~~~java
import org.hibernate.jpa.HibernateHints;

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint(HibernateHints.HINT_READ_ONLY, true);
query.setHint(HibernateHints.HINT_FETCH_SIZE, 200);
~~~

This is **Hibernate-dependent code**, not portable JPA. If you switch providers, these constants will no longer apply and behavior may differ.

### 3.3. Never Guess Hint Names

A plausible-looking string:

~~~java
query.setHint("myapp.database.fastQuery", true);
~~~

will not speed up the database if nothing recognizes it. Providers may silently ignore unrecognized hints without throwing an error.

Similarly, concepts like "query result caching" often require Hibernate- or EclipseLink-specific configuration; do not invent `jakarta.persistence.query.cacheable` and assume it is standard.

## 4. Sample Entities for Applying Hints

Assume an application managing orders, customers, and order lines. Entities are stripped down to focus on JPQL and hints.

### 4.1. Customer

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 150)
    private String name;

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

### 4.2. OrderStatus

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

### 4.3. PurchaseOrder

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status = OrderStatus.NEW;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @OrderBy("id ASC")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
~~~

### 4.4. OrderLine

~~~java
package com.example.shop.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    private int quantity;

    protected OrderLine() {}
}
~~~

In this example:

- `PurchaseOrder.customer` is to-one `LAZY`.
- `PurchaseOrder.lines` is one-to-many `LAZY`.
- `@Version` enables optimistic locking when updating entities.
- List queries over `PurchaseOrder` may not need to load `Customer` or `OrderLine`.
- When related data is needed, entity graphs and JPQL fetch joins are options to compare.

These snippets illustrate mappings; real applications need appropriate constructors, invariants, and schema migrations.

## 5. Standard Hint `jakarta.persistence.query.timeout`

Timeout is one of the easiest hints to understand, yet also one of the most frequently over-interpreted.

### 5.1. Setting a Timeout When Running JPQL

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status " +
    "ORDER BY o.createdAt DESC",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setHint("jakarta.persistence.query.timeout", 3000);

List<PurchaseOrder> orders = query.getResultList();
~~~

The value `3000` means **three thousand milliseconds** under the hint's semantics. However, there is no absolute guarantee that the query will stop at the exact 3.000-second mark.

### 5.2. Why Is Timeout a "Request" Rather Than an Exact Timer?

Actual enforcement depends on:

- Does the JPA provider recognize and apply the hint?
- Does the provider pass the timeout down to the JDBC `Statement`?
- Do the JDBC driver and database support canceling an in-flight query?
- Does the driver round the timeout to whole seconds?
- Is the query waiting on locks, executing SQL, transferring rows over the network, or materializing objects?
- Is timeout checked at the database, driver, or another framework layer?

For example, a provider might convert `3000` ms into `Statement.setQueryTimeout(3)`, since JDBC query timeout is typically expressed in seconds. That is one implementation strategy; **not every provider uses the exact same method or rounding rule**.

### 5.3. What Exceptions Can Occur?

If a query timeout is enforced and exceeded:

- `QueryTimeoutException` may indicate the statement timed out while the transaction was not marked rollback-only per JPA classification.
- Another `PersistenceException` may be thrown if the failure impacts the transaction or the provider/driver wraps errors differently.
- Some environments throw vendor-specific exceptions that a framework translates into another type.

Never write logic that catches only one exception type and assumes all timeouts behave identically. After an error, determine whether the transaction is still usable or marked rollback-only before proceeding.

### 5.4. Do Not Use Timeout to Fix Poor SQL

An unfiltered query loading millions of entities:

~~~java
SELECT o FROM PurchaseOrder o
~~~

can be slow because of missing indexes, large joins, deep offsets, or association loading. `query.timeout` can serve as an operational guardrail, while the root fix is designing proper queries, pagination, projections, and indexes.

### 5.5. Query Timeout Differs from Total HTTP Request Time

If a request also performs:

1. Authentication and input validation.
2. Waiting for a connection from the pool.
3. Executing the query.
4. Mapping entities to DTOs.
5. Calling external APIs.
6. Serializing JSON.

then `jakarta.persistence.query.timeout` **does not guarantee the entire request finishes within three seconds**. Managing API SLAs requires combining timeouts across transactions, connection pools, HTTP servers, and downstream dependencies—not just JPA hints.

## 6. Standard Hint `jakarta.persistence.lock.timeout`

Query timeout bounds overall query execution within provider/driver capabilities. **Lock timeout** governs lock wait duration in pessimistic locking scenarios.

### 6.1. Using with `setLockMode(...)`

~~~java
import jakarta.persistence.LockModeType;

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.id = :id",
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
query.setHint("jakarta.persistence.lock.timeout", 500);

PurchaseOrder order = query.getSingleResult();
~~~

Intended semantics:

- JPA requests a pessimistic lock on selected entities.
- The `lock.timeout` hint supplies the desired 500 ms wait limit.
- The database and provider must support an appropriate wait/nowait mechanism for it to be honored accurately.
- The call requires an active transaction suitable for pessimistic locking.

### 6.2. Lock Timeout Does Not Turn a Normal Query into a Locking Query

This configuration is meaningless if you expect it to lock rows automatically:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint("jakarta.persistence.lock.timeout", 500);
// setLockMode(...) was not called.
~~~

The lock timeout hint alone **does not request a pessimistic lock**. You must specify the appropriate `LockModeType` for operations that actually need locking.

### 6.3. Lock Timeout May Not Have Millisecond Precision

Some databases only support `NOWAIT`, coarse-grained `WAIT` units, or session/statement-level mechanisms. Some providers do not support arbitrary timeout values. Therefore:

- `500` must not be interpreted as "guaranteed to fail after exactly 0.5 seconds."
- `0` is commonly used to request no-wait behavior where supported, though portability varies across DBs and providers.
- Do not rely solely on a lock timeout hint to guarantee whole-transaction deadlines.
- Verify with a test where two transactions genuinely contend for the same row.

### 6.4. Distinguishing the Two Lock Exceptions

JPA defines exceptions related to pessimistic locking:

- `LockTimeoutException`: per JPA classification, a lock timeout where only the statement fails rather than rolling back the entire transaction.
- `PessimisticLockException`: a pessimistic locking failure that marks the transaction for rollback per JPA classification.

Providers and databases can report errors with differing severity. When catching these errors, inspect transaction status, framework exception translation, and retry policies; never keep using a broken transaction as if nothing happened.

### 6.5. Lock Timeout Differs from Optimistic Locking

`@Version`/`LockModeType.OPTIMISTIC` implements optimistic locking, detecting conflicts on update/version checks. Lock timeout specifically applies to **pessimistic lock** waiting; it does not speed up or slow down optimistic locking in the same way.

Under high contention, choose a concurrency strategy based on workload: optimistic locking, pessimistic locking, conditional updates, or an appropriate isolation level.

## 7. Cache Hints: `cache.retrieveMode` and `cache.storeMode`

JPA provides second-level caching depending on provider and entity configuration. Two standard hints tune how the provider interacts with that cache.

### 7.1. CacheRetrieveMode

~~~java
import jakarta.persistence.CacheRetrieveMode;

query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);
~~~

Under cache retrieve-mode semantics: requests **bypassing retrieval of entity state from the second-level cache** during operations using this hint, instead of reading from the cache normally.

Values:

- `CacheRetrieveMode.USE`: may read from the cache.
- `CacheRetrieveMode.BYPASS`: bypasses reading data from the cache.

Do not read `BYPASS` as "bypass every cache on the server," because the **first-level cache (persistence context) still follows its own identity map and managed-state rules**.

### 7.2. CacheStoreMode

~~~java
import jakarta.persistence.CacheStoreMode;

query.setHint(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);
~~~

Standard values:

| CacheStoreMode | General Meaning |
|---|---|
| `USE` | Allows normal cache storage behavior |
| `BYPASS` | Skips storing entries in the cache per store-mode semantics |
| `REFRESH` | Requests refreshing cached state from the data source where supported |

Exact behavior also depends on whether the entity is marked cacheable, how the provider manages the second-level cache, and JPA rules.

### 7.3. Example Query Bypassing Second-Level Cache

~~~java
TypedQuery<Customer> query = em.createQuery(
    "SELECT c FROM Customer c WHERE c.id = :id",
    Customer.class
);

query.setParameter("id", customerId);

query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

List<Customer> customers = query.getResultList();
~~~

Do not infer that this query necessarily emits fresh `SELECT` loading for every call: the first-level cache might already hold `Customer`, and managed-entity return rules still apply. Furthermore, JPQL queries themselves normally execute SQL to determine the result set, while the **second-level entity cache** affects loading entity state; those are distinct layers.

### 7.4. Second-Level Entity Cache Differs from Query-Result Cache

This is an important distinction.

The **second-level entity cache** stores entity state by identity as configured. A **query-result cache** stores lists of IDs/results returned by a query, and query-result caching is typically a provider-specific feature.

Hibernate example:

~~~java
import org.hibernate.jpa.HibernateHints;

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setHint(HibernateHints.HINT_CACHEABLE, true);
~~~

This is a **Hibernate-specific hint**. It does not become standard JPA merely because it is passed to `TypedQuery.setHint()`.

For query-result caching to take effect, you also need query cache enabled, cache regions configured, invalidation wired up, and Hibernate support in place. Setting `HINT_CACHEABLE = true` without enabling the underlying cache system will not cache query results.

### 7.5. Caching Does Not Directly Fix Stale Entities in the Context

If `Customer` is already managed and outside code modifies the database row using raw JDBC/native SQL outside JPA, setting `cache.retrieveMode = BYPASS` on a query does not automatically overwrite fields already present on the managed entity.

You may need:

~~~java
em.refresh(customer);
~~~

or an appropriate `clear()`/`reload()` sequence after flushing pending changes. Note that `clear()` discards unflushed changes, so use it intentionally.

## 8. Entity Graph Hints: `fetchgraph` and `loadgraph`

A common JPQL issue is N+1 queries.

Suppose an application loads 100 `PurchaseOrder` entities, then accesses `Customer` and `Lines` inside a loop:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    // LAZY associations may trigger extra SQL queries.
    System.out.println(order.getStatus());
}
~~~

When a screen also needs `Customer`, you can use an **entity graph** to guide the fetch plan without writing a dedicated JPQL fetch join for every variation.

### 8.1. Creating a Graph Dynamically

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");
~~~

Applying it to a query:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setHint("jakarta.persistence.fetchgraph", graph);

List<PurchaseOrder> orders = query.getResultList();
~~~

The `fetchgraph` hint takes an `EntityGraph` object—not an arbitrary string name, unless using other APIs/overloads designed for named entity graphs.

### 8.2. Fetch Graph Semantics

With `fetchgraph`, attributes specified in the graph are treated as needing to be fetched; attributes **not listed** are treated according to fetch-graph `LAZY` semantics within provider limits and specification rules. Providers are still permitted to load more state than the strict minimum.

Do not claim:

> "`fetchgraph` will always execute a single SQL `JOIN`."

False. An entity graph specifies a **fetch plan**, not a commitment to one fixed SQL shape. A provider may use joins, secondary queries, batch fetching, or other techniques.

### 8.3. Load Graph Semantics

~~~java
query.setHint("jakarta.persistence.loadgraph", graph);
~~~

With `loadgraph`:

- Attributes listed in the graph are requested to be fetched.
- Attributes omitted from the graph retain their default fetch semantics from the entity mapping.
- If an entity has an `EAGER` to-one mapping not listed in the graph, `loadgraph` preserves the mapping's `EAGER` default for that attribute.

Conceptual comparison table:

| Aspect | `fetchgraph` | `loadgraph` |
|---|---|---|
| Attributes included in graph | Requested to fetch | Requested to fetch |
| Attributes omitted from graph | Follow fetch-graph `LAZY` semantics | Follow default mapping fetch semantics |
| Guaranteed single SQL query? | No | No |
| Guaranteed zero N+1 in all use cases? | No | No |
| Usable via `Query.setHint(...)`? | Yes | Yes |

Because providers may load additional state beyond the minimum requested, never use entity graphs as a security mechanism to hide sensitive fields. To restrict exposed API fields, use DTO projections and explicit serialization control.

### 8.4. Graphs with Subgraphs

If `PurchaseOrder.customer` has an `address` association and a screen needs both:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<Customer> customerGraph =
    graph.addSubgraph("customer");

customerGraph.addAttributeNodes("address");
~~~

This assumes `Customer` has a mapped attribute named `address`. Subgraphs let you express deeper loading needs without dragging the whole object graph into every query.

### 8.5. NamedEntityGraph

You can declare a graph on the entity:

~~~java
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
@Entity
public class PurchaseOrder {
    // ...
}
~~~

And retrieve it at runtime:

~~~java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.withCustomer");

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint("jakarta.persistence.loadgraph", graph);
~~~

This is useful when the same fetch plan is reused across multiple queries.

### 8.6. When to Prefer JPQL Fetch Join Over a Graph

Example:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "JOIN FETCH o.customer " +
    "WHERE o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();
~~~

`JOIN FETCH` describes fetching directly in JPQL; an entity graph describes the fetch plan separately outside the query.

Considerations:

- If a query always needs a specific association, a JPQL fetch join can be very clear.
- If you want to reuse the same query with multiple fetch plans, an entity graph is more flexible.
- For large to-many collections, both fetch joins and entity graphs can cause row multiplication, duplicate references, and pagination issues.
- If a screen only needs a few fields, a DTO projection usually transfers far less data than loading full entities plus a graph.

## 9. `@NamedQuery` Combined with `@QueryHint`

Besides runtime `setHint`, JPA lets you configure hints on named queries.

### 9.1. Declaring a Named JPQL Query

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.NamedQuery;
import jakarta.persistence.QueryHint;

@Entity
@NamedQuery(
    name = "PurchaseOrder.findPaid",
    query = "SELECT o FROM PurchaseOrder o " +
            "WHERE o.status = :status " +
            "ORDER BY o.createdAt DESC",
    hints = {
        @QueryHint(
            name = "jakarta.persistence.query.timeout",
            value = "3000"
        )
    }
)
public class PurchaseOrder {
    // ...
}
~~~

**Note:** the snippet above shows only the relevant annotations; in real project code, the class still requires `@Id` and fields as in the earlier full entity example.

### 9.2. Executing the Named Query

~~~java
TypedQuery<PurchaseOrder> query =
    em.createNamedQuery(
        "PurchaseOrder.findPaid",
        PurchaseOrder.class
    );

query.setParameter("status", OrderStatus.PAID);
List<PurchaseOrder> orders = query.getResultList();
~~~

`PurchaseOrder.findPaid` is a registered JPA query name, not a SQL function or table name.

### 9.3. Why Is the Value in the Annotation a String?

`@QueryHint` is a Java annotation, and its `value` attribute is declared as `String`. Thus:

~~~java
@QueryHint(
    name = "jakarta.persistence.query.timeout",
    value = "3000"
)
~~~

is valid annotation metadata syntax. In the runtime API, the equivalent typically passes an `Integer`:

~~~java
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

The provider reads the annotation and converts the string appropriately for hints it recognizes. If the value is invalid or unsupported by the provider, behavior depends on contract/implementation—verify rather than assuming every string parses cleanly.

### 9.4. NamedQuery with Provider-Specific Hints

You can declare:

~~~java
@NamedQuery(
    name = "PurchaseOrder.activeWithReadHint",
    query = "SELECT o FROM PurchaseOrder o " +
            "WHERE o.status <> :cancelled",
    hints = {
        @QueryHint(
            name = "org.hibernate.readOnly",
            value = "true"
        )
    }
)
~~~

This illustrates a **Hibernate-specific hint**; verify exact hint names against the constants and Hibernate documentation for your project's version. Never take a provider-specific string and treat it as standard across every JPA implementation.

In runtime Java code, using provider constants avoids typos. Inside Java annotations, `@QueryHint.name` requires a compile-time `String` constant expression, so provider constants work if declared as compile-time constants.

## 10. Query Hints in Spring Data JPA Repositories

Spring Data JPA provides `@QueryHints` to attach JPA `@QueryHint` entries to repository-managed queries.

Example:

~~~java
import jakarta.persistence.QueryHint;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.QueryHints;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.status = :status"
    )
    @QueryHints({
        @QueryHint(
            name = "jakarta.persistence.query.timeout",
            value = "3000"
        )
    })
    List<PurchaseOrder> findByStatusWithTimeout(
        @Param("status") OrderStatus status
    );
}
~~~

When applying this in a real project, remember to import:

~~~java
import org.springframework.data.repository.query.Param;
~~~

There are **two annotation layers** here:

- `@QueryHints` from Spring Data JPA attaches hints to the repository method.
- `@QueryHint` from Jakarta Persistence defines each specific name/value pair.

Spring Data is an additional framework; this code is not portable to plain Jakarta Persistence applications without Spring Data.

### 10.1. Count Queries and Pagination

When a repository method returns `Page<T>`, Spring Data may generate an accompanying count query. Spring Data's `@QueryHints` provides configuration attributes such as `forCounting` to decide whether hints also apply to the count query:

~~~java
@QueryHints(
    value = {
        @QueryHint(
            name = "jakarta.persistence.query.timeout",
            value = "3000"
        )
    },
    forCounting = false
)
~~~

If a hint such as fetch graph or fetch size only makes sense for the main query, applying it to the count query can be meaningless or cause unintended behavior. Inspect the actual SQL queries generated by Spring Data rather than judging solely by the repository signature.

### 10.2. `@Transactional(readOnly=true)` Is Not Equivalent to a Query Hint

A repository method:

~~~java
@Transactional(readOnly = true)
List<PurchaseOrder> findAllByStatus(OrderStatus status);
~~~

declares a Spring transaction policy/hint, not a JPA query timeout or specific entity graph.

In Spring/Hibernate integration, `readOnly` can influence flush behavior depending on configuration, yet it is not universally identical to Hibernate's query-level `HINT_READ_ONLY` across all versions and scenarios.

## 11. What Can `Query.getHints()` Help Inspect?

JPA provides:

~~~java
Map<String, Object> hints = query.getHints();
~~~

Example:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint("jakarta.persistence.query.timeout", 3000);

Map<String, Object> hints = query.getHints();

hints.forEach((name, value) -> {
    System.out.println(name + " = " + value);
});
~~~

This inspects **the Query's configuration** as recorded by the provider. It helps when:

- Checking which hint values are recorded on a `Query`.
- Debugging a named query carrying metadata hints from annotations.
- Verifying whether framework-created queries carry expected configuration.
- Comparing configuration before and after `setHint()`.

However, it has an important limitation.

### 11.1. `getHints()` Is Not Definitive Proof That SQL Applied the Hint

There is a gap between:

1. Application calling `setHint()` without throwing an error.
2. Provider recognizing the hint name.
3. Provider recording the hint in `Query` metadata.
4. Provider translating the hint into JDBC/SQL behavior.
5. Database/driver actually enforcing the expected runtime behavior.

`getHints()` mainly inspects the JPA configuration layer; it **does not replace checking SQL, logs, drivers, or behavioral tests** in lower layers.

Under JPA semantics, providers may silently ignore unsupported hints. Whether a hint appears in the map must be interpreted according to provider contracts; never write an assertion claiming "if the map contains the key, the DB definitely supports it."

### 11.2. Organizing a Technical Inspection Step

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint("jakarta.persistence.query.timeout", 3000);

Object actual = query.getHints().get(
    "jakarta.persistence.query.timeout"
);

System.out.println("Configured timeout hint: " + actual);
~~~

That check is only **step one**. The next step is executing a suitable query and observing actual timeout behavior against the live provider and database.

## 12. Unrecognized Hints: Why Might the Application Not Throw an Error?

JPA was designed for extensibility: providers can define numerous custom hints. When calling:

~~~java
query.setHint("vendor.feature.not.available", true);
~~~

a provider may ignore an unrecognized hint without failing. While that prevents a provider-specific hint name from breaking an application on another provider, it introduces a risk:

> A `setHint(...)` call executing without error **does not prove** the feature actually worked.

### 12.1. Do Not Treat "No Exception" as a Support Test

Example:

~~~java
query.setHint("jakarta.persistence.query.timeout", 250);
query.getResultList();
~~~

If the query completes in under 250 ms, succeeding normally proves nothing about timeout enforcement: even if the hint is completely ignored, a fast query still succeeds.

To test a feature, write a test that creates **conditions where the hint's effect is observable**, then inspect logs, exceptions, or SQL. Even then, avoid tight exact-millisecond assertions that cause flaky tests.

### 12.2. Wrong Value Type Differs from an Unrecognized Hint

Example:

~~~java
query.setHint("jakarta.persistence.query.timeout", "very-fast");
~~~

The hint name may be valid, yet the value type is invalid. A provider might throw an exception or reject/convert the value in its own way; do not assume "setHint returned" means the value is valid.

At runtime, pass the type specified by the API/hint—for instance, `Integer` milliseconds for timeouts, enums for cache modes, and `EntityGraph<?>` for entity graphs.

### 12.3. Even Standard Hints Can Have Support Limitations

Several standard hints carry advisory semantics and are defined in the JPA specification *if supported*. For example, lock timeout may be restricted because the underlying database does not support waiting on locks for an arbitrary timeout.

Therefore, classify support across multiple levels:

- **The provider recognizes the hint.**
- **The provider can map the hint onto the current database/driver.**
- **The behavior is observed under a real test scenario.**
- **The behavior can be relied upon portably or only on this specific stack.**

## 13. Layered Guide for Verifying Hint Support

This is the most critical discipline when using query hints in production systems.

### Layer 1: Identify the JPA API and Namespace

Verify whether the project uses:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Query;
~~~

or legacy APIs:

~~~java
import javax.persistence.EntityManager;
~~~

The hint namespace must match your API/provider generation. Never copy `javax.persistence.*` strings from older articles into a modern Jakarta application expecting guaranteed compatibility.

### Layer 2: Identify the Provider and Version

Check persistence unit configuration, dependencies, or startup logs. In Hibernate, constant names and supported hints evolve across major versions. EclipseLink has its own hint catalog.

The JPA specification only guarantees **portable** behavior for standard features; vendor extensions must be verified for your exact provider version.

### Layer 3: Identify the Database and JDBC Driver

A lock timeout hint may work on PostgreSQL yet behave differently on another database. A fetch size hint may be interpreted differently by a driver depending on connection mode. A query timeout may be rounded or ignored.

Never conclude support solely at the Java layer when enforcement depends on the database.

### Layer 4: Inspect Query Metadata

Use `getHints()` or provider inspection utilities to confirm the configured value was recorded.

This serves as evidence at the **JPA layer**, not the execution layer.

### Layer 5: Observe SQL and JDBC

Enable SQL logging, parameter logging at an appropriate level, JDBC/driver logs, or metrics. For hints affecting execution plans, examine actual generated SQL and database `EXPLAIN` output.

For timeout hints, SQL text may remain unchanged even when the JDBC `Statement` is configured; SQL logs alone are insufficient in that case, so use JDBC tracing/proxies or behavioral tests.

### Layer 6: Run Tests That Produce Observable Differences

- Timeout: a genuinely slow, controlled query.
- Lock timeout: two transactions contending for the same row.
- Fetch graph: load entities and count SQL queries plus association loading states.
- Cache: measure hits/misses and SQL counts across multiple persistence contexts.
- Provider-specific query cache: inspect cache regions and invalidation.

### Layer 7: Document Limitations and Fallback Policies

A feature support matrix should record:

- Hint name and value.
- Tested provider/version.
- Database and JDBC driver.
- Actual level of support.
- Preconditions for use.
- If the hint has no effect, does business logic stay correct or is an alternative required?

Never turn "worked once in a test" into an unconditional guarantee across all environments.

## 14. Illustrative Support Verification Matrix

The table below is a **testing documentation template**, not verified results for any specific stack.

| Hint or Feature | Behavior to Observe | How to Verify | Risks / Limitations |
|---|---|---|---|
| `query.timeout` | Sufficiently slow query cancels / times out | Integration test + JDBC trace/exception | Driver/DB limits; not millisecond-exact |
| `lock.timeout` | Waiting for pessimistic lock is bounded | Two transactions contending for one row | Only certain WAIT/NOWAIT modes may work |
| `fetchgraph` | Listed associations follow fetch plan | SQL count, check loaded state | Does not guarantee a single SQL statement |
| `loadgraph` | Unlisted attributes retain mapping defaults | Compare SQL against mappings | Provider may fetch more than minimum |
| `cache.retrieveMode` | Bypasses or uses second-level entity cache | Cache stats across distinct contexts | First-level cache still applies |
| `cache.storeMode` | Cache is populated/refreshed as configured | Cache stats and reloads | Requires entity/provider cache enabled |
| Hibernate read-only | Queried entities restrict dirty checking per Hibernate contract | Mutate managed entity and flush in test | Not equivalent to general readOnly transaction |
| Hibernate fetch size | JDBC fetch size is set | JDBC trace/driver metrics | Hint only; streaming depends on driver |
| Hibernate query cache | Repeated query hits cache | Cache stats and SQL count | Requires enabling query cache and invalidation |
| SQL optimizer hint | SQL/plan reflects hint | SQL logs + DB `EXPLAIN` | Syntax and names are DB-specific |

Fill in "Supported/Unsupported/Partial" **only after testing** on your target provider and database.

## 15. Testing Query Timeout Properly

An integration test can configure a timeout and run a query slow enough to observe cancellation.

### 15.1. Do Not Test Timeout with an Instant Query

Weak test:

~~~java
@Test
void timeoutIsSet() {
    TypedQuery<Long> query = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o",
        Long.class
    );

    query.setHint("jakarta.persistence.query.timeout", 1);
    query.getSingleResult(); // A fast query can still succeed.
}
~~~

This proves nothing about timeout enforcement. If the query finishes in a few milliseconds, it passes with or without the hint.

### 15.2. Creating a Controlled Slow Query

You can use a heavy query over an appropriately sized test fixture or a **database-specific** sleep function in an isolated test environment (such as `pg_sleep` in PostgreSQL). These techniques usually require native SQL rather than portable JPQL.

Skeleton:

~~~java
@Test
void timeoutMayInterruptSlowQuery() {
    Query query = em.createNativeQuery(
        // Intentionally slow test SQL written specifically
        // for the target test database.
        slowDatabaseSpecificSql
    );

    query.setHint(
        "jakarta.persistence.query.timeout",
        1000
    );

    assertThrows(
        PersistenceException.class,
        () -> query.getResultList()
    );
}
~~~

This is an **illustrative test skeleton**, not a copy-paste assertion guaranteed on every provider. Since timeout may not be supported, the test should record actual support and exception types rather than forcing every provider to throw `PersistenceException` at the exact one-second mark.

### 15.3. Avoid Tight Wall-Clock Assertions

An assertion such as:

~~~java
assertTrue(elapsedMillis < 1050);
~~~

is easily flaky due to OS scheduling, networking, machine load, JIT warm-up, and timeout rounding. Better practices:

- Run a control comparison of the slow query without a timeout.
- Leave a wide enough time window to distinguish canceled vs. uncanceled runs.
- Inspect exception types, DB query state, and transaction status.
- Run controlled repetitions and note variance.
- Never run heavy lock/sleep tests against a production database.

### 15.4. Timeout May Differ Between JPQL and Native Queries

A provider might handle timeouts differently across JPQL, Criteria, and native SQL, especially when using provider-specific APIs. Always test the **same query style your application actually executes** before drawing conclusions about production behavior.

## 16. Testing Lock Timeout with Two Transactions

To observe `lock.timeout`, you need **genuine lock contention**, not a single fast `SELECT` inside one transaction.

### 16.1. Scenario

~~~text
Transaction A                         Transaction B
-----------------------------------   ----------------------------------
BEGIN                                 BEGIN
Lock Order #100 with PESSIMISTIC_WRITE
                                      Attempt to lock Order #100
                                      with lock.timeout = 500 ms
Hold lock so B must wait
                                      -> May time out if supported
COMMIT or ROLLBACK
                                      Roll back / close transaction
~~~

### 16.2. Coordination Pseudocode

~~~java
// Transaction A, EntityManager A:
emA.getTransaction().begin();

PurchaseOrder locked = emA.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE
);

// Keep Transaction A open under controlled test synchronization.

// Transaction B, EntityManager B:
emB.getTransaction().begin();

TypedQuery<PurchaseOrder> query = emB.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.id = :id",
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
query.setHint("jakarta.persistence.lock.timeout", 500);

// Execute while A still holds the lock.
// Observe exception, wait duration, and transaction status.
query.getSingleResult();
~~~

This is pseudocode: real tests need explicit cross-thread synchronization, an existing Order fixture, framework-level test timeouts, and cleanup of both A and B in `finally`. Never use arbitrary sleeps hoping two transactions execute in the desired order.

### 16.3. Check at Which Level the Transaction Rolls Back

After a timeout, the provider may throw `LockTimeoutException` or `PessimisticLockException`, with different rollback rules. Tests should not assume Transaction B remains usable. Check transaction state or roll back/close the context safely.

### 16.4. Never Share One `EntityManager` Across Two Concurrent Transactions

`EntityManager` is not thread-safe. When simulating contention, use two separate `EntityManager` instances, two real transactions, and separate connections. When using Spring `@Transactional` on two threads, ensure both transaction boundaries are created through proper transaction managers/proxies.

## 17. Verifying Entity Graphs and N+1

Given:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint("jakarta.persistence.loadgraph", graph);
List<PurchaseOrder> orders = query.getResultList();
~~~

A verification plan:

1. Create fixtures with multiple orders across multiple customers.
2. Clear the persistence context/caches between runs so previously loaded entities do not skew results.
3. Run the query without a graph; count SQL queries while accessing `order.getCustomer().getName()`.
4. Run the query with the graph; count SQL queries the same way.
5. Compare round trips and loaded data against your real DB and provider.
6. Verify payloads/DTOs do not accidentally traverse other lazy associations causing another N+1.

### 17.1. Do Not Replace SQL Counting with `getHints()`

Seeing the graph in `getHints()` does not prove the query eliminated N+1. Only SQL tracing and association-access inspection verify that.

### 17.2. Do Not Assume a Graph Forces a `JOIN`

A provider may emit:

~~~sql
SELECT ... FROM purchase_order ...
SELECT ... FROM customer WHERE id IN (...)
~~~

instead of:

~~~sql
SELECT ... FROM purchase_order
JOIN customer ON ...
~~~

Both can satisfy the provider's loading plan. The business goal is reducing unnecessary SQL and ensuring required data is loaded for the use case, not always forcing one specific `JOIN` syntax.

### 17.3. Collection Fetches and Pagination

If a graph includes `lines` (to-many) and the query paginates:

~~~java
query.setFirstResult(0);
query.setMaxResults(20);
~~~

carefully inspect generated SQL and results. Fetching a collection can multiply rows and force the provider into in-memory pagination or warnings. When paginating large Order lists, prefer a two-step query or DTO projection:

1. Select the page of Order IDs.
2. Load the data needed for that page via a separate query or targeted fetch plan.

An entity graph hint does not fix flawed pagination design.

## 18. Verifying Caching Across Multiple Persistence Contexts

A common testing mistake:

~~~java
Customer customer = em.find(Customer.class, id);
Customer again = em.find(Customer.class, id);
~~~

If no SQL runs on the second call, that does **not** prove the second-level cache worked. It could simply be the same `EntityManager`'s **first-level cache**.

### 18.1. A Better Cache Test Design

~~~text
Transaction / EntityManager A:
    Load Customer #10
    Commit/close

Transaction / EntityManager B:
    Load Customer #10
    Observe SQL / cache hit

Transaction / EntityManager C:
    Retry with CacheRetrieveMode.BYPASS
    Observe SQL / cache access
~~~

Ensure the provider's second-level cache is actually enabled and `Customer` has an appropriate cache policy.

### 18.2. Use Provider Statistics When Available

Hibernate exposes cache and query statistics through its own API if enabled. You can observe:

- Second-level cache hits/misses/puts.
- Query cache hits/misses.
- Prepared statement / query execution counts.

These counters can be affected by concurrent tests; isolate fixtures, cache regions, and requests.

### 18.3. Do Not Use Query Cache to Sidestep Consistency

Frequently updated order tables may be a poor fit for query-result caching if invalidation is complex or strict freshness is required. Before enabling query caching, evaluate:

- Does the data change often or rarely?
- Does the query repeat often enough to benefit?
- How is the cache invalidated when entities update?
- Can writes outside JPA leave the cache stale?
- Are TTL/eviction policies and monitoring configured?

## 19. Hibernate-Specific: Read-Only Query Hint

Some use cases read many entities purely for reporting without modifying them in the persistence context. Hibernate offers a provider-specific read-only hint:

~~~java
import org.hibernate.jpa.HibernateHints;

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
);

query.setHint(HibernateHints.HINT_READ_ONLY, true);

List<PurchaseOrder> orders = query.getResultList();
~~~

Depending on version and configuration, Hibernate can optimize dirty-checking snapshots for entities loaded in read-only mode.

Keep these distinctions clear:

- **Hibernate read-only entities/queries** are not a DB constraint preventing all `UPDATE`s.
- They do not replace application authorization.
- They do not turn the entire transaction read-only.
- They do not necessarily change the state of entities that were already managed before the query in the way a developer might assume.
- Calling setters on a read-only entity does not flush changes normally; modifying such an entity requires understanding and toggling read-only status per Hibernate's contract.

If an application only needs a few columns for a report, a projection DTO:

~~~java
List<Object[]> rows = em.createQuery(
    "SELECT o.id, o.totalAmount FROM PurchaseOrder o",
    Object[].class
).getResultList();
~~~

may be even better than loading thousands of managed entities just to read them. The read-only hint is a situational optimization, not a universal answer for every query.

### 19.1. Do Not Confuse with `@Transactional(readOnly=true)`

Spring's transaction-level `readOnly` may translate into session/connection configuration or hints depending on the transaction manager, yet it is **not identical** to setting `HINT_READ_ONLY` on every `Query` in all versions and scenarios. Verify provider integration and runtime behavior.

### 19.2. Do Not Use Read-Only to Protect Sensitive Data

An object loaded in read-only mode can still hold fields the caller should not see. To protect data, enforce authorization and DTO projections at the query and API layers rather than setting a hint.

## 20. Hibernate-Specific: Fetch Size

For large result sets, some providers let you hint fetch size to the JDBC driver.

~~~java
import org.hibernate.jpa.HibernateHints;

TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "ORDER BY o.id",
    PurchaseOrder.class
);

query.setHint(HibernateHints.HINT_FETCH_SIZE, 200);
~~~

`HINT_FETCH_SIZE` is a Hibernate-specific hint. A value of `200` suggests fetching rows in batches of 200, yet **it does not limit the query to returning only 200 entities**.

Distinguish:

| API | Purpose |
|---|---|
| `setMaxResults(200)` | Caps the logical number of query results |
| `HINT_FETCH_SIZE = 200` | Suggests batch fetch size to JDBC/driver, not a result cap |
| `setFirstResult(200)` | Skips leading results for pagination |
| Streaming/scrolling APIs | How results are consumed, provider/driver-dependent |

### 20.1. Fetch Size Alone Does Not Enable Streaming

Some drivers require specific transaction or connection settings to stream large row sets. If the application still calls `getResultList()` and holds everything in memory, fetch size does not guarantee low RAM usage.

For large exports, also evaluate:

- Projections instead of full entities.
- Pagination or keyset pagination.
- Streaming APIs and proper stream closing.
- Persistence context size.
- JDBC driver settings.
- Transaction duration and connection occupancy.

Never set fetch size and assume memory issues are solved.

## 21. SQL Optimizer Hints Are Not Portable JPA Hints

Databases may support proprietary SQL optimizer hints—for example, comment directives to prefer an index or join strategy.

JPQL:

~~~java
SELECT o FROM PurchaseOrder o WHERE o.status = :status
~~~

has no **universal portable SQL optimizer hint syntax** across all providers and databases that an application can freely embed into JPQL and expect passed unchanged into SQL.

Some providers offer:

- Injecting SQL comments/hints into generated SQL.
- Customizing SQL via extensions.
- Specifying index/plan hints through vendor APIs.
- Falling back to native SQL when database-specific features are genuinely needed.

All of these must be verified against the real provider and database.

### 21.1. Optimizer Hints Do Not Replace Indexes

If a query routinely filters with:

~~~sql
WHERE status = ?
ORDER BY created_at DESC
~~~

evaluate indexes based on selectivity, data volume, and workload. An index on `(status, created_at)` might help in one system, but decide using `EXPLAIN` and real measurements.

Never force an index purely from one isolated benchmark; the optimizer may have good reasons to pick another plan.

### 21.2. Never Turn Provider-Specific Optimizations into Business Rules

If a hint works only on Oracle or Hibernate, application code must still stay **functionally correct** if the hint is ignored—unless the deployment architecture explicitly treats that provider/database as a mandatory requirement.

Performance tweaks should never silently determine whether an order can be placed; business correctness belongs in domain predicates enforced by transactions and constraints.

## 22. Query Hints and Transaction Boundaries

Some hints are meaningful only inside an appropriate transaction.

### 22.1. Pessimistic Locking Requires a Transaction

~~~java
@Transactional
public PurchaseOrder lockOrder(Long id) {
    return em.createQuery(
            "SELECT o FROM PurchaseOrder o WHERE o.id = :id",
            PurchaseOrder.class
        )
        .setParameter("id", id)
        .setLockMode(LockModeType.PESSIMISTIC_WRITE)
        .setHint("jakarta.persistence.lock.timeout", 500)
        .getSingleResult();
}
~~~

`@Transactional` here assumes Spring or an equivalent environment with a real transaction interceptor; verify imports and configuration. Without an active transaction, pessimistic locking can throw `TransactionRequiredException`.

### 22.2. Hints Do Not Commit Transactions

Even when query timeouts or cache hints are set, transaction completion still belongs to the transaction owner.

~~~text
begin transaction
   |
   +-- persist(order)
   +-- query.setHint(...)
   +-- query.getResultList()
   +-- flush (may happen)
   |
   +-- commit or rollback
~~~

Hints do not replace `flush()`, `commit()`, or `rollback()`.

### 22.3. Query Hints Differ from `FlushModeType`

~~~java
query.setFlushMode(FlushModeType.AUTO);
~~~

and:

~~~java
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

are independent controls. Flush mode governs synchronizing pending changes before the query executes; timeout affects execution duration where supported.

Do not use timeout to control when pending inserts/updates flush, and do not use `COMMIT` flush mode to configure query timeout.

### 22.4. Timeouts Can Affect Transaction State

If a query times out, some databases mark the transaction aborted or require rollback before executing further SQL. While JPA distinguishes statement-only timeout exceptions from transaction-level failures, applications must inspect actual transaction status.

Never catch a timeout blindly and try to commit prior changes without verifying the transaction is still valid.

## 23. Avoid Overly Broad Global Hints

A common source of trouble:

~~~java
// Pseudocode: configuring an ultra-low timeout across every query
// in the application without categorizing use cases.
globalDefaultQueryTimeout = 100;
~~~

A 100 ms timeout may fit fast key lookups, yet fail approved heavy aggregation reports. Conversely, a 60-second timeout on simple queries can tie up request threads too long during DB lock contention.

Categorize workloads:

- **Fast lookups:** short timeout, small projections.
- **Paginated lists:** moderate timeout, proper indexes, bounded results.
- **Batch reports:** separate timeout, run asynchronously in background jobs rather than blocking HTTP request transactions.
- **Pessimistic locks:** short controlled wait limit with retry/concurrency handling.
- **Rarely changing reference data:** consider caching when appropriate.
- **Associations needed for one screen:** targeted entity graphs or projections.

A hint that fits one query is not automatically right for all queries.

## 24. Query Hints in Repository/Service Architecture

A clean separation of concerns:

~~~text
REST Controller
       |
       v
Application Service / Use Case
       |
       +-- Defines SLA and transaction boundary
       |
       v
Repository
       |
       +-- JPQL / Criteria
       +-- Parameters
       +-- Use-case-specific query hints
       |
       v
JPA Provider + Database
~~~

Repositories can encapsulate technical hints like timeouts or fetch graphs, while services/use cases define business requirements: what data a screen needs, whether locking is required, and what deadline is appropriate.

### 24.1. Never Forward Arbitrary Client Hint Names to the Provider

An API payload like:

~~~json
{
  "filter": "PAID",
  "hintName": "org.hibernate.someOption",
  "hintValue": "anything"
}
~~~

must never be passed directly to `query.setHint(...)` from user input. That lets clients manipulate provider features, trigger heavy load, or introduce uncontrolled behavior.

Instead, controllers accept valid business parameters, and repositories apply a **predefined, tested** set of server-side hints.

### 24.2. Define Helpers When Hints Repeat

~~~java
public final class QueryOptions {

    private QueryOptions() {}

    public static <T> TypedQuery<T> withTimeout(
            TypedQuery<T> query,
            int timeoutMillis) {

        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException(
                "Timeout must be positive"
            );
        }

        query.setHint(
            "jakarta.persistence.query.timeout",
            timeoutMillis
        );
        return query;
    }
}
~~~

Usage:

~~~java
TypedQuery<PurchaseOrder> query =
    em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    );

QueryOptions.withTimeout(query, 3000);
List<PurchaseOrder> orders = query.getResultList();
~~~

Helpers promote consistency and prevent time-unit mistakes. Still, a helper **does not guarantee the provider enforces the timeout**. Maintain integration tests and provider support notes.

### 24.3. Prioritize Correctness First, Then Optimize

If a query must see changes made earlier in the same transaction, do not use cache/query hints to work around flush rules. If the application must lock a row, do not pass `lock.timeout` without `setLockMode`. If you want 20 records, use `setMaxResults(20)` or pagination—not fetch size.

## 25. When a Hint Is Unsupported: Fallback Strategies

Not every ignored hint is a critical bug. Distinguish **optimization hints** from **requirements essential for business correctness**.

### 25.1. Optimization-Only Hints

For example, `HINT_FETCH_SIZE` aims to reduce network round trips, yet if the provider or driver ignores it, the query still returns accurate results.

Fallback:

- Continue using the query.
- Monitor metrics and performance.
- Optimize via pagination, projections, or driver settings if needed.
- Do not fail the application simply because an exact fetch size was not applied.

### 25.2. Hints Related to Operational Deadlines

If query timeout is unsupported, the query may still return correct data while exceeding SLA. Fallbacks should consider:

- JDBC/connection/database-level timeouts where available and verified.
- Service or API gateway deadlines.
- Improving query plans and indexes.
- Bounding result size and paginating.
- Circuit breakers or cancellation where supported.

Do not treat `setHint("jakarta.persistence.query.timeout", ...)` as your sole defense against overload.

### 25.3. Hints Related to Locking

If lock timeout is unsupported yet the business needs "do not wait long on contention," you may need tested DB-specific mechanisms or a different concurrency strategy.

If locking is **mandatory for correctness**, the application must ensure transactions and locking actually work—never accept silent skipping and continue writing as if a lock were held.

### 25.4. Fallbacks for Entity Graphs

If a graph produces overly heavy queries or fails to deliver expected performance:

- Use targeted JPQL fetch joins.
- Use DTO projections.
- Split into a query for IDs and a query for associations.
- Use provider-supported batch fetching.
- Re-measure SQL count and payload size.

Do not mark every association globally `EAGER` just because one screen needs rich data.

## 26. Common Mistakes

### 26.1. Believing `setHint()` Without Error Means Supported

~~~java
query.setHint("my.unknown.hint", true);
~~~

A provider can ignore an unrecognized hint without throwing an exception. **Verify behavior**, not just syntax.

### 26.2. Using the Legacy Namespace in a Jakarta Application

~~~java
query.setHint("javax.persistence.query.timeout", 3000);
~~~

In projects using `jakarta.persistence`, use the matching name:

~~~java
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

Providers may maintain compatibility aliases, yet you should not rely on aliases unverified.

### 26.3. Confusing Timeout Units

~~~java
query.setHint("jakarta.persistence.query.timeout", 3);
~~~

Under standard semantics, `3` means **milliseconds**, not three seconds. For roughly three seconds, pass `3000`.

### 26.4. Passing the Wrong Value Type

~~~java
query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    "BYPASS"
);
~~~

In the standard runtime API, pass the enum:

~~~java
query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);
~~~

Do not assume providers parse every string identically.

### 26.5. Confusing JPA `@QueryHint` with Spring `@QueryHints`

~~~java
@QueryHints(...)
~~~

is a Spring Data JPA annotation; each `@QueryHint` inside is a JPA annotation. Standard `@NamedQuery(hints = @QueryHint(...))` works without Spring.

### 26.6. Confusing Fetch Size with Returned Row Count

`HINT_FETCH_SIZE = 200` is not equivalent to `setMaxResults(200)`. The query can still return hundreds of thousands of entities.

### 26.7. Confusing Read-Only Queries with Read-Only Transactions

Hibernate's read-only hint carries provider-specific entity dirty-checking semantics, not database immutability or DB access control.

### 26.8. Setting Lock Timeout Without Locking

`jakarta.persistence.lock.timeout` matters when the operation requests a pessimistic lock. Setting the hint without `setLockMode(PESSIMISTIC_*)` does not acquire row locks.

### 26.9. Using `getHints()` as Proof of Runtime Effectiveness

`query.getHints()` reflects query configuration; confirming optimization requires observing SQL, metrics/cache stats, or runtime behavior.

### 26.10. Using Entity Graphs as a Security Tool

Entity graphs guide the fetch plan without guaranteeing providers only load listed fields. Never use them in place of authorization or DTO projections.

### 26.11. Enabling Query Cache on Frequently Mutated Data

With frequent invalidations, query caching can add maintenance overhead and cause stale-read confusion. Evaluate update frequency and cache regions carefully.

### 26.12. Testing Only on H2 and Extrapolating to Production

Lock timeout, query timeout, optimizer hints, batch fetching, and caching can behave very differently across H2, PostgreSQL, MySQL, Oracle, and SQL Server. Always verify DB-dependent behavior on the target stack.

## 27. Checklist Before Adding a New Query Hint

Before merging code containing a hint, answer clearly:

1. **What is the goal of the hint?** Timeout, cache, fetch plan, locking, fetch size, or tracing?
2. **Is there a dedicated standard JPA API instead?** E.g., `setMaxResults`, `setLockMode`, `setFlushMode`.
3. **Is the hint name standard Jakarta Persistence or a vendor extension?**
4. **If an extension, which provider and version support it?**
5. **What value type is expected?** Integer ms, enum, `EntityGraph`, Boolean, or string in annotations?
6. **Is the hint applied at the `Query`, named query, or repository method level?**
7. **Does it affect other queries or Spring Data count queries?**
8. **Does it require an active transaction or lock mode?**
9. **Can its effect be observed via logs, JDBC traces, cache stats, or behavioral tests?**
10. **If the hint is ignored, does business logic still behave correctly?**
11. **Has it been tested on production-like DB, JDBC driver, and provider versions?**
12. **Have fallbacks and support limits been documented?**

For optimization-only hints, degraded performance fallback is acceptable. For hints tied to correctness or concurrency safety, never rely on unverified behavior.

## 28. Practice Exercises

### Exercise 1. Identifying Query Hints

Given:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setMaxResults(50);
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

**Question:** Which call binds a JPQL parameter, which caps the row count, and which sets a query hint?

**Answer:** `setParameter` binds `:status`; `setMaxResults(50)` limits returned results; `setHint(..., 3000)` requests a query timeout. They serve three distinct roles.

### Exercise 2. Timeout Units

A developer writes:

~~~java
query.setHint("jakarta.persistence.query.timeout", 5);
~~~

and claims to have configured a five-second timeout.

**Answer:** Incorrect under standard hint units. `5` means five milliseconds; for five seconds, pass `5000`. Precision also depends on provider, driver, and database.

### Exercise 3. NamedQuery

~~~java
@NamedQuery(
    name = "Order.findNew",
    query = "SELECT o FROM PurchaseOrder o " +
            "WHERE o.status = :status",
    hints = @QueryHint(
        name = "jakarta.persistence.query.timeout",
        value = "2000"
    )
)
~~~

**Question:** Why is `value = "2000"` a `String`, whereas `setHint` usually passes numeric `2000`?

**Answer:** `@QueryHint.value` is typed as `String` in Java annotations. The runtime `Query.setHint` API takes `Object`, and timeouts typically use `Integer` milliseconds.

### Exercise 4. Hibernate-Specific Query Hint

~~~java
query.setHint(HibernateHints.HINT_CACHEABLE, true);
~~~

**Question:** Can this be used unchanged if switching to EclipseLink?

**Answer:** Not portable. It is a Hibernate constant/extension that may not exist or be understood in EclipseLink. Check EclipseLink's equivalent configuration or remove the optimization if unneeded.

### Exercise 5. Verifying Hint Recognition

Code runs without error:

~~~java
query.setHint("not.a.real.hint", true);
query.getResultList();
~~~

**Question:** Does this prove the hint was applied?

**Answer:** No. Providers can silently ignore unrecognized hint names. You need documentation, metadata inspection, and behavioral verification.

### Exercise 6. Entity Graph

An Order list screen needs `Customer.name` without `Order.lines`.

**Question:** What should be done to reduce N+1 queries?

**Suggested answer:** Use an `EntityGraph<PurchaseOrder>` with attribute `customer` and apply `jakarta.persistence.loadgraph` or `fetchgraph`, or use a JPQL fetch join or DTO projection. Verify against actual SQL rather than assuming a graph always emits a single `JOIN` or guarantees zero extra queries.

### Exercise 7. Cache Hint

~~~java
query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);
~~~

**Question:** Does this mean bypassing every already-managed object in the `EntityManager`?

**Answer:** No. This hint governs second-level cache retrieval; the first-level persistence context still follows its identity map and managed-entity rules.

### Exercise 8. Lock Timeout

A query sets:

~~~java
query.setHint("jakarta.persistence.lock.timeout", 500);
~~~

without calling `setLockMode`.

**Question:** Does this guarantee the database locks selected rows?

**Answer:** No. Lock timeout does not request a lock. Call `setLockMode(PESSIMISTIC_*)` inside an active transaction and verify DB/provider support.

### Exercise 9. Fetch Size

~~~java
query.setHint(HibernateHints.HINT_FETCH_SIZE, 100);
~~~

**Question:** Will the query return at most 100 entities?

**Answer:** No. Fetch size is a JDBC/driver hint on how rows are fetched in chunks, not a cap on logical result count. Use `setMaxResults(100)` to return at most 100 results.

### Exercise 10. Timeout Test

A query completes in 10 ms after setting a 1000 ms timeout.

**Question:** Can you conclude the provider supports query timeout?

**Answer:** No. A fast query succeeds even when the timeout is ignored. Test with a controlled slow query and observe cancellation/exceptions on the real stack.

### Exercise 11. Spring Data Count Query

A `Page<PurchaseOrder>` repository applies fetch-related hints to the main query, affecting the count query as well.

**Question:** What should be inspected?

**Answer:** Inspect how Spring Data builds the count query and configure `@QueryHints` options like `forCounting = false` when appropriate. Separate entity-fetching needs from counting needs.

### Exercise 12. Business-Critical Hint

Business requirements forbid waiting long on locks, yet the production database does not support the desired lock timeout.

**Question:** Should you continue relying on `setHint("jakarta.persistence.lock.timeout", 500)`?

**Answer:** No. Design another concurrency/deadline mechanism supported and tested on your DB and provider, or adjust the business contract. An ignored hint can leave requests hanging unexpectedly.

### Exercise 13. Different Providers

Two environments run the same JPQL and `jakarta.persistence.query.timeout`; Environment A cancels slow queries while Environment B does not.

**Question:** Does this necessarily mean the JPQL query is wrong?

**Answer:** No. Inspect provider, version, JDBC driver, database, timeout translation, and query type. Standard hints still have implementation-dependent execution limits.

### Exercise 14. Query-Level Optimization and Transactions

A repository sets `setHint(HibernateHints.HINT_READ_ONLY, true)` on a query, and later the service mutates another managed entity in the same transaction.

**Question:** Is it guaranteed the entire transaction writes nothing?

**Answer:** No. The read-only query hint applies per Hibernate semantics to that query and its loaded entities; it does not automatically forbid every write across the transaction.

## 29. Workflow for Applying Query Hints in Real Projects

~~~text
Operational requirement of a JPQL query
                 |
                 v
     Dedicated standard JPA API exists?
                 |
          +------+------+
          |             |
         Yes            No
          |             |
       Use API      Consider query hint
          |             |
          +------+------+
                 |
                 v
     Standard Jakarta or vendor hint?
                 |
          +------+------+
          |             |
      Standard      Provider-specific
          |             |
     Right value     Right constant,
     type &          version & DB
     semantics
          |             |
          +------+------+
                 |
                 v
        Configure Query / NamedQuery
                 |
                 v
        Inspect getHints() (configuration)
                 |
                 v
        Inspect SQL / JDBC / metrics
                 |
                 v
        Behavioral integration tests
                 |
                 v
        Document support & fallbacks
                 |
                 v
        Monitor in production
~~~

During verification, **choose evidence appropriate for the hint type**. Timeouts require timing/cancellation tests; caches need hit/miss stats and SQL counts; graphs require fetch behavior inspection; lock timeouts need two contending transactions; optimizer hints need SQL plans; fetch size needs driver traces.

No single `getHints().containsKey(...)` check suffices for every hint kind.

## 30. Summary of Principles

~~~text
JPQL describes "WHAT DATA TO FETCH"
      |
      +-- WHERE, JOIN, ORDER BY, parameters
      |
      v
Query hints describe "HOW TO ADVISE EXECUTION"
      |
      +-- query.timeout
      +-- lock.timeout
      +-- cache.retrieveMode / cache.storeMode
      +-- fetchgraph / loadgraph
      +-- provider-specific options
      |
      v
JPA provider decides enforcement within support limits
      |
      v
JDBC / Database executes
      |
      v
Measure and verify: DID THE HINT ACTUALLY TAKE EFFECT?
~~~

Key takeaways:

1. **`setHint(name, value)` passes advice to the JPA provider**, not a portable command forcing every database to behave identically.
2. **Use `TypedQuery` when possible** to clarify result types; hints can be set via `Query.setHint` or `TypedQuery.setHint`.
3. **Standard Jakarta Persistence hints differ from provider extensions.** Vendor extensions like Hibernate fetch size, read-only, and query cache must be verified per version.
4. **`@NamedQuery(hints = @QueryHint(...))` configures hints in metadata**, whereas `setHint(...)` configures at runtime. `@QueryHint.value` is a `String`.
5. **`query.timeout` and `lock.timeout` address different concerns.** Timeouts can be limited by provider/driver/DB and are not whole-request deadlines.
6. **Cache retrieve/store modes govern the second-level entity cache**, not query-result caching, and do not bypass managed entities in the first-level context.
7. **`fetchgraph` and `loadgraph` guide fetch plans**, without promising a single SQL `JOIN`, acting as security controls, or replacing DTO projections.
8. **`getHints()` inspects Query configuration yet cannot prove runtime effect.** Unrecognized hints may be silently ignored.
9. **Do not confuse `setMaxResults` with fetch size, `setLockMode` with lock timeout, or `setFlushMode` with query timeout.** Each API controls a separate concern.
10. **Verify with integration tests on target provider, JDBC driver, and database**, under conditions where the hint's effect is genuinely observable.
11. **Design fallbacks for unsupported hints.** Performance degradation is acceptable for optimization hints; critical concurrency or deadline guarantees require verified enforcement.
12. **JPQL and transaction correctness outweigh hint micro-optimizations.** Get queries, indexes, transactions, and entity loading right before tuning provider-specific knobs.

Effective use of query hints is not about adding more `setHint(...)` calls—it is about **identifying a concrete goal, honoring contracts, understanding support limits, and measuring actual runtime behavior**. With disciplined verification, query hints become a valuable optimization tool without blindly coupling your application to one provider or database.
