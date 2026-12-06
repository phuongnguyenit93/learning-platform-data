# Declaring Named Queries for Management and Reuse in JPA

In applications using **Jakarta Persistence (JPA)**, many features repeat the same query: fetching orders by customer, counting orders in a given status, or returning data for a list screen. If each service writes its own JPQL string inline, queries easily diverge in filter predicates, sort orders, and parameter names.

A **named query** is a JPA mechanism that lets you **declare a static JPQL query with an identifier name**, then invoke it by that name wherever needed.

Example:

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByStatus",
    query = "SELECT o FROM PurchaseOrder o " +
            "WHERE o.status = :status ORDER BY o.id DESC"
)
~~~

At the data access layer:

~~~java
List<PurchaseOrder> orders = em.createNamedQuery(
        "PurchaseOrder.findByStatus",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .getResultList();
~~~

These two parts have different responsibilities:

- **Declaration:** assigns a name, defines the JPQL structure, and declares the required parameters.
- **Usage:** looks up the name, binds parameter values, applies pagination/hints when appropriate, and executes.

Named queries help **reuse and centrally manage queries**, though they are not stored procedures, not materialized tables, and do not automatically make every SQL query faster.

This lesson is part of the **JPQL Basics** chapter, focusing on `@NamedQuery`, `@NamedQueries`, `EntityManager.createNamedQuery`, parameters, result types, encapsulation, configuration errors, and choosing between named queries and dynamic queries.

## 1. Why Do We Need Named Queries?

Suppose an e-commerce application retrieves confirmed orders in multiple places:

~~~java
// OrderReportService
em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
);

// CustomerDashboardService
em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
);

// OrderExportService
em.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
);
~~~

When the business adds `createdAt DESC` ordering, a maintainer might forget to update one of the three places. Results across screens become inconsistent.

With a named query:

~~~text
            Define JPQL in one place
                      |
             @NamedQuery("PurchaseOrder.findByStatus")
                      |
         +------------+------------+
         |            |            |
         v            v            v
     Dashboard      Report       Export
         |            |            |
         +------------+------------+
                      |
            createNamedQuery(...)
                      |
                      v
                JPA provider
                      |
                      v
                   Database
~~~

Common benefits:

1. **Reduces duplicated JPQL strings:** avoids copying the entire query across multiple services.
2. **Gives meaningful names:** calling code references `PurchaseOrder.findByStatus` instead of a long JPQL string.
3. **Centralizes static queries:** makes it easy to find the declaration to adjust shared predicates.
4. **Separates query structure from parameters:** the same query works across different `status` values.
5. **Allows early metadata parsing/validation by the provider:** some JPQL errors can be caught at persistence unit startup, depending on the provider.
6. **Supports multiple result types:** entities, scalars, aggregates, or DTO constructor expressions.

However, **named queries do not replace repository/service design and transaction management**. They are simply query metadata managed by the provider.

## 2. @NamedQuery: Defining a Named JPQL Query

The `jakarta.persistence.NamedQuery` annotation has two primary attributes (along with optional configuration):

| Attribute | Meaning |
| --- | --- |
| `name` | Identifier used to retrieve the query in the persistence unit |
| `query` | Static JPQL query string |
| `hints` | Optional provider query hints |
| `lockMode` | Optional lock mode appropriate for the query and specification |

Example:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.NamedQuery;

@Entity
@NamedQuery(
    name = "PurchaseOrder.findByStatus",
    query = "SELECT o FROM PurchaseOrder o " +
            "WHERE o.status = :status ORDER BY o.id DESC"
)
public class PurchaseOrder {
    // @Id, fields, constructors...
}
~~~

Note the components:

- `PurchaseOrder.findByStatus` is the **identifier chosen by the application**.
- `SELECT o FROM PurchaseOrder o` is **JPQL**, where `PurchaseOrder` is the **JPA entity name**.
- `o.status` is a **mapped Java attribute**.
- `:status` is a **named parameter**, bound at execution time.
- `ORDER BY o.id DESC` specifies the result order.

This is **not** SQL referencing physical table `purchase_orders` and column `order_status`. Even when physical table/column names differ from Java names, JPQL uses the entity/attribute model.

### 2.1. Named Queries Are Persistence Unit Metadata

A named query can be declared alongside an entity, yet once registered, the query name lives in **persistence unit scope**, not as a method callable only on an object instance of that class.

For example:

~~~java
em.createNamedQuery(
    "PurchaseOrder.findByStatus",
    PurchaseOrder.class
);
~~~

does not require an existing `PurchaseOrder` instance before calling. `EntityManager` retrieves the query definition by name from the persistence unit metadata.

This also means **named query names must be unique within the persistence unit** under metadata rules. Never declare two different queries with the same name `PurchaseOrder.findByStatus` on different entities in the same persistence unit.

### 2.2. Naming Conventions

JPA does not mandate `EntityName.methodName`, but this convention is helpful:

~~~text
PurchaseOrder.findByStatus
PurchaseOrder.findByCustomerAndStatus
PurchaseOrder.countByStatus
PurchaseOrder.summaryByStatus
Customer.findByEmail
Product.searchByName
~~~

Best practices:

- Choose a prefix indicating the entity or business group.
- Use clear action names: `find`, `count`, `search`, `summary`.
- Be consistent with casing; query names are exact-match identifiers.
- Never embed user input inside query names.
- Avoid vague names like `query1`, `q2`, or `listAllData`.

The name is neither a Java path nor SQL. It is a **metadata lookup key**.

## 3. Complete Illustrative Model

This lesson uses Java 17+, Jakarta Persistence 3.x, and customer/order entities. Subsequent examples assume both entities are managed by JPA within the same persistence unit.

### 3.1. Enum OrderStatus

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

### 3.2. Entity Customer

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 180)
    private String email;

    protected Customer() {
    }

    public Customer(String email) {
        this.email = Objects.requireNonNull(email);
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
~~~

### 3.3. Entity PurchaseOrder Declaring Multiple Named Queries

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
import jakarta.persistence.NamedQueries;
import jakarta.persistence.NamedQuery;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
@NamedQueries({
    @NamedQuery(
        name = "PurchaseOrder.findByCustomerAndStatus",
        query =
            "SELECT o FROM PurchaseOrder o " +
            "WHERE o.customer.id = :customerId " +
            "AND o.status = :status " +
            "ORDER BY o.createdAt DESC, o.id DESC"
    ),
    @NamedQuery(
        name = "PurchaseOrder.countByStatus",
        query =
            "SELECT COUNT(o) FROM PurchaseOrder o " +
            "WHERE o.status = :status"
    ),
    @NamedQuery(
        name = "PurchaseOrder.summaryByStatus",
        query =
            "SELECT new com.example.shop.dto.OrderSummary(" +
            "o.id, o.orderCode, c.email, o.totalAmount) " +
            "FROM PurchaseOrder o JOIN o.customer c " +
            "WHERE o.status = :status " +
            "ORDER BY o.id DESC"
    ),
    @NamedQuery(
        name = "PurchaseOrder.findWithCustomer",
        query =
            "SELECT o FROM PurchaseOrder o " +
            "JOIN FETCH o.customer " +
            "WHERE o.id = :orderId"
    )
})
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "order_code",
        nullable = false,
        unique = true,
        length = 60
    )
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status = OrderStatus.DRAFT;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            String orderCode,
            Customer customer,
            BigDecimal totalAmount) {
        this.orderCode = Objects.requireNonNull(orderCode);
        this.customer = Objects.requireNonNull(customer);
        this.totalAmount = Objects.requireNonNull(totalAmount);
    }

    @PrePersist
    void initializeCreatedAt() {
        if (createdAt == null) {
            createdAt = LocalDateTime.now();
        }
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Customer getCustomer() {
        return customer;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void confirm() {
        status = OrderStatus.CONFIRMED;
    }
}
~~~

Key points:

- `@NamedQueries` groups **multiple `@NamedQuery` annotations** on a single entity.
- Each query's `name` is distinct and looked up by exact string.
- `query` is JPQL; `o.customer.id` navigates through the `customer` association.
- `OrderStatus` is mapped with `@Enumerated(EnumType.STRING)`, so the Java parameter has the enum type.
- `summaryByStatus` uses a JPQL **constructor expression** to instantiate a DTO.
- `findWithCustomer` uses `JOIN FETCH` to eagerly fetch the `customer` association for an order.

`@PrePersist` only illustrates setting a timestamp on persist. Production applications may supply timestamps from the domain layer or use an appropriate auditing mechanism; that does not change how named queries work.

### 3.4. DTO for Named Query Projection

A JPQL constructor expression requires a class with a matching constructor. A Java record provides a canonical constructor matching its components in order:

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;

public record OrderSummary(
    Long id,
    String orderCode,
    String customerEmail,
    BigDecimal totalAmount
) {
}
~~~

The JPQL query:

~~~jpql
SELECT new com.example.shop.dto.OrderSummary(
    o.id,
    o.orderCode,
    c.email,
    o.totalAmount
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
ORDER BY o.id DESC
~~~

returns `OrderSummary`, **not a managed `PurchaseOrder`**. Records instantiated via constructor projection are result value objects; do not call `EntityManager.persist(summary)` or rely on entity dirty checking to update them.

### 3.5. Illustrative Relational Schema

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(180) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(60) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE INDEX idx_orders_customer_status_created
    ON purchase_orders (
        customer_id,
        status,
        created_at,
        id
    );
~~~

This SQL and index illustrate database design rather than code automatically emitted from annotations. When using Flyway or Liquibase, write corresponding migrations.

## 4. Invoking a Named Query via EntityManager.createNamedQuery

JPA provides an overload accepting the query name and result class:

~~~java
TypedQuery<PurchaseOrder> query =
    em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    );
~~~

`TypedQuery<PurchaseOrder>` declares that the expected result type is the `PurchaseOrder` entity.

### 4.1. Binding Parameters and Fetching a List

~~~java
List<PurchaseOrder> orders = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", 42L)
    .setParameter("status", OrderStatus.CONFIRMED)
    .getResultList();
~~~

What happens here:

1. The name `PurchaseOrder.findByCustomerAndStatus` is looked up in metadata.
2. The provider creates a query object for this invocation.
3. `customerId` and `status` are bound with the current values.
4. `getResultList()` executes and returns the result list.
5. The result is a `List<PurchaseOrder>`, which may be empty if no records match.

**Do not concatenate values directly into JPQL strings.** The named query already contains parameter placeholders; at execution time, `setParameter` safely binds values and separates query structure from data.

### 4.2. A Query Object Is Not Cached Result Records

Every time you call:

~~~java
em.createNamedQuery("PurchaseOrder.findByCustomerAndStatus",
                    PurchaseOrder.class);
~~~

you are creating/retrieving a **query object that can accept parameters and execute** based on registered metadata. Using a named query **does not mean** JPA returns precomputed data from a previous call.

The provider may optimize JPQL parsing/compilation or cache query plans, depending on implementation. A query result cache, if enabled, is a separate mechanism and is not turned on merely by using a named query.

### 4.3. Same Named Query, Different Parameter Sets

~~~java
List<PurchaseOrder> draftOrders = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", 42L)
    .setParameter("status", OrderStatus.DRAFT)
    .getResultList();

List<PurchaseOrder> confirmedOrders = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", 42L)
    .setParameter("status", OrderStatus.CONFIRMED)
    .getResultList();
~~~

There is **one query definition**, executed with **two different parameter values**.

Never share a single `Query` instance globally across requests or threads. `Query` and `EntityManager` should be scoped appropriately to each invocation's parameters and transaction.

## 5. Using @NamedQueries to Manage Multiple Queries

When an entity has several access patterns, `@NamedQueries` can group the definitions:

~~~java
@NamedQueries({
    @NamedQuery(
        name = "Customer.findByEmail",
        query = "SELECT c FROM Customer c WHERE c.email = :email"
    ),
    @NamedQuery(
        name = "Customer.countAll",
        query = "SELECT COUNT(c) FROM Customer c"
    )
})
@Entity
public class Customer {
    // ...
}
~~~

This is an **independent supplemental example** showing declarations on `Customer`. If applied to a project, place the annotations on the appropriate class and avoid declaring duplicate names within the persistence unit.

### 5.1. When to Use Single @NamedQuery vs. @NamedQueries?

- One query: use `@NamedQuery`.
- Multiple queries declared together on one class: use `@NamedQueries`, or repeatable `@NamedQuery` annotations in supported Jakarta Persistence/Java versions.
- Unrelated business queries: place them on their respective entities instead of crowding everything onto a single class.

**Annotation placement does not restrict where a query may be invoked**. Once registered in the persistence unit, any `EntityManager` belonging to that persistence unit can call it by name.

### 5.2. Naming Scope: Avoiding Collisions

Bad example:

~~~java
// On Customer:
@NamedQuery(name = "findAll", query = "SELECT c FROM Customer c")

// On PurchaseOrder:
@NamedQuery(name = "findAll", query = "SELECT o FROM PurchaseOrder o")
~~~

Both names are `findAll`, colliding inside the same persistence unit. Use:

~~~text
Customer.findAll
PurchaseOrder.findAll
~~~

**Do not assume query names are automatically namespaced by the declaring class.** Only the exact name you declare serves as the lookup key.

## 6. Named Parameters vs. Positional Parameters

JPQL supports named parameters:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id = :customerId
  AND o.status = :status
~~~

Binding:

~~~java
query.setParameter("customerId", customerId);
query.setParameter("status", status);
~~~

This is usually the clearest option for complex queries because parameter names convey meaning.

JPQL also supports positional parameters:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.customer.id = ?1
  AND o.status = ?2
~~~

Binding:

~~~java
query.setParameter(1, customerId);
query.setParameter(2, status);
~~~

### 6.1. Which One Should You Choose?

| Criterion | Named Parameter | Positional Parameter |
| --- | --- | --- |
| JPQL example | `:customerId` | `?1` |
| Binding | `setParameter("customerId", value)` | `setParameter(1, value)` |
| Readability | Self-documenting with multiple filters | Compact when there are very few parameters |
| Risk | Misspelled name, missing binding | Mixed-up order or index |
| Recommendation for long named queries | Usually easier to maintain | Still valid if used consistently |

Avoid mixing both styles in the same JPQL query without good reason; follow a clear convention per query.

### 6.2. Binding Enums and Java Types

Given field:

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

the JPQL predicate:

~~~jpql
WHERE o.status = :status
~~~

should receive the **Java enum value**:

~~~java
query.setParameter("status", OrderStatus.CONFIRMED);
~~~

Do not assume that because the SQL column stores `"CONFIRMED"` as text, you must bind a `String` in JPQL. JPQL compares mapped attributes using the **entity's Java type**.

### 6.3. Do Not Inject User Input into Query Structure

This is an anti-pattern:

~~~java
String queryText =
    "SELECT o FROM PurchaseOrder o WHERE o.orderCode = '" +
    userInput + "'";
~~~

Concatenating user data directly into a query risks escaping bugs, logic flaws, and injection.

With a named query:

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByCode",
    query = "SELECT o FROM PurchaseOrder o " +
            "WHERE o.orderCode = :orderCode"
)
~~~

and:

~~~java
query.setParameter("orderCode", userInput);
~~~

the JPQL structure never changes based on input.

If users can choose the `ORDER BY` column or `ASC`/`DESC` direction, **you cannot bind a field name as a regular parameter value**. Field names are **query structure** and must be selected from an allowlist or built safely via Criteria API or controlled dynamic queries.

## 7. getResultList and getSingleResult

Both APIs execute read queries, but their result contracts differ.

### 7.1. getResultList()

~~~java
List<PurchaseOrder> orders = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.DRAFT)
    .getResultList();
~~~

If there are no matches, an empty list is returned. For **0..N results**, this is usually the right choice.

### 7.2. getSingleResult()

For a named query selecting by ID:

~~~java
PurchaseOrder order = em.createNamedQuery(
        "PurchaseOrder.findWithCustomer",
        PurchaseOrder.class
    )
    .setParameter("orderId", orderId)
    .getSingleResult();
~~~

This API enforces a single-result contract:

- `NoResultException` if no result exists.
- `NonUniqueResultException` if the result is not unique.
- Other persistence or transaction exceptions may occur if query/DB errors arise.

Example handling not-found:

~~~java
import jakarta.persistence.NoResultException;

public PurchaseOrder findWithCustomer(
        EntityManager em,
        Long orderId) {
    try {
        return em.createNamedQuery(
                "PurchaseOrder.findWithCustomer",
                PurchaseOrder.class
            )
            .setParameter("orderId", orderId)
            .getSingleResult();
    } catch (NoResultException ex) {
        return null;
    }
}
~~~

**Catch only the appropriate exception.** Do not catch `RuntimeException` and treat SQL errors, malformed JPQL, or permission errors as "no data."

Alternatively, you can use `getResultList()` for a single-row lookup when avoiding exceptions for missing records:

~~~java
List<PurchaseOrder> rows = em.createNamedQuery(
        "PurchaseOrder.findWithCustomer",
        PurchaseOrder.class
    )
    .setParameter("orderId", orderId)
    .getResultList();

PurchaseOrder order =
    rows.isEmpty() ? null : rows.get(0);
~~~

When querying by known primary key and **no special fetch plan is required**, `em.find(PurchaseOrder.class, id)` is usually cleaner than a named query. However, a named query with `JOIN FETCH` is useful when an explicit association needs to be loaded eagerly.

## 8. Named Queries Returning Aggregate Results

A query does not have to return an entity. Example counting orders by status:

~~~java
@NamedQuery(
    name = "PurchaseOrder.countByStatus",
    query = "SELECT COUNT(o) FROM PurchaseOrder o " +
            "WHERE o.status = :status"
)
~~~

Invocation:

~~~java
Long count = em.createNamedQuery(
        "PurchaseOrder.countByStatus",
        Long.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .getSingleResult();
~~~

For JPQL `COUNT`, the result type is `Long`. It returns a count value even when matching records total 0.

Other aggregates:

~~~jpql
SELECT SUM(o.totalAmount)
FROM PurchaseOrder o
WHERE o.status = :status
~~~

~~~jpql
SELECT AVG(o.totalAmount)
FROM PurchaseOrder o
WHERE o.status = :status
~~~

When using them in named queries, verify the JPQL result type and handle `NULL` for aggregates that may have no matching records. Do not cast every result to `PurchaseOrder.class` just because the named query is declared on `PurchaseOrder`.

## 9. Named Queries with DTO Constructor Expressions

Using the definition:

~~~java
@NamedQuery(
    name = "PurchaseOrder.summaryByStatus",
    query =
        "SELECT new com.example.shop.dto.OrderSummary(" +
        "o.id, o.orderCode, c.email, o.totalAmount) " +
        "FROM PurchaseOrder o JOIN o.customer c " +
        "WHERE o.status = :status " +
        "ORDER BY o.id DESC"
)
~~~

Invocation:

~~~java
List<OrderSummary> summaries = em.createNamedQuery(
        "PurchaseOrder.summaryByStatus",
        OrderSummary.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .getResultList();
~~~

Key points:

1. JPQL `new` requires the **fully qualified class name** in the constructor expression.
2. Argument types and order must match an accessible constructor.
3. `OrderSummary` is a DTO/record, not a managed entity.
4. The query can select only the columns needed for the UI.
5. DTO projection prevents serializers from accidentally traversing the entire entity graph.

If the DTO changes packages or constructor signatures, update the JPQL string in the named query accordingly. Providers that validate queries at startup may catch constructor mismatches early; do not assume all providers validate everything at the exact same stage.

### 9.1. Why Doesn't a DTO Projection Need Flushing to Persist the DTO?

`SELECT new ...` only specifies how each result row is instantiated into a Java object upon query execution. It is not an `INSERT` or `UPDATE` into the database.

If managed entities have pending changes in the same transaction, flush mode can affect the data the query sees; however, instantiating the DTO itself does not make the DTO managed or persistable.

## 10. Paginating a Named Query

A static named query can still be paginated at execution time:

~~~java
int page = 2;
int size = 20;

List<PurchaseOrder> orders = em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.CONFIRMED)
    .setFirstResult(page * size)
    .setMaxResults(size)
    .getResultList();
~~~

`setFirstResult` and `setMaxResults` are applied to the **per-call query object**, without altering `@NamedQuery` metadata.

Result evaluation:

- `setFirstResult(40)` skips the first 40 results in query order.
- `setMaxResults(20)` caps the response to at most 20 results.
- `ORDER BY o.createdAt DESC, o.id DESC` keeps pagination deterministic when orders share timestamps.
- `page` here is 0-indexed; validate non-negative inputs and avoid integer overflow when multiplying by `size` in production code.

**Pagination requires a stable ordering.** Without `ORDER BY`, the database does not guarantee page consistency. If sorting only by `createdAt` when timestamps can tie, adding `id` as a tie-breaker is good practice.

### 10.1. Total Count Uses a Separate Count Query

When an API returns a page along with total count, define a count query matching the filter criteria.

For example, to count orders filtered by both customer and status, declare:

~~~java
@NamedQuery(
    name = "PurchaseOrder.countByCustomerAndStatus",
    query =
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.customer.id = :customerId " +
        "AND o.status = :status"
)
~~~

Invocation:

~~~java
Long total = em.createNamedQuery(
        "PurchaseOrder.countByCustomerAndStatus",
        Long.class
    )
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.CONFIRMED)
    .getSingleResult();
~~~

Do not reuse the earlier `countByStatus` for customer-filtered pages because its filter predicates do not match the list query.

### 10.2. Avoid Collection Fetch Joins When Paginating

A named query with `JOIN FETCH` over a **to-many** association can multiply SQL rows, preventing offset/limit on the parent from behaving as expected and causing the provider to paginate in memory or fail depending on configuration.

In `PurchaseOrder.findWithCustomer`, the fetch join is **to-one**, so it does not multiply rows per child the way collection fetch joins do. Even so, check query plans and fetch strategies for large lists.

When paginating root entities while loading child collections, consider two-step queries, batch fetching, or DTO projections instead of blindly applying `setMaxResults` to a collection fetch join.

## 11. Named Queries and Execution Timing

The annotation:

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByStatus",
    query = "SELECT o FROM PurchaseOrder o WHERE o.status = :status"
)
~~~

only declares metadata. It **does not execute automatically** at application startup.

At the call:

~~~java
TypedQuery<PurchaseOrder> query =
    em.createNamedQuery(
        "PurchaseOrder.findByStatus",
        PurchaseOrder.class
    );
~~~

JPA constructs a query object from metadata. The SQL read typically executes when you call:

~~~java
query.setParameter("status", OrderStatus.DRAFT);
List<PurchaseOrder> rows = query.getResultList();
~~~

The provider may validate or compile JPQL during startup or when the query is created/executed. **A named query does not mean a persistently connected SQL prepared statement kept open from boot time.**

### 11.1. Flush Mode During Named Query Execution

If a transaction has unflushed managed entities:

~~~java
em.persist(newOrder);

List<PurchaseOrder> rows = em.createNamedQuery(
        "PurchaseOrder.findByStatus",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.DRAFT)
    .getResultList();
~~~

Under `FlushModeType.AUTO` per the JPA contract, the provider must ensure query results reflect relevant pending changes; it may flush before the query. However, not every `SELECT` triggers a flush.

You can set flush mode on the query object if needed:

~~~java
query.setFlushMode(
    jakarta.persistence.FlushModeType.COMMIT
);
~~~

With `COMMIT`, the visibility of pending changes to queries before commit is not uniformly guaranteed. **Named queries do not start a new transaction or commit one**; they run within the active transaction and persistence context of the execution site.

### 11.2. Can Named Queries Run Outside a Transaction?

Ordinary `SELECT` queries may run in a suitable context without manually calling `begin`, depending on the `EntityManager` model and container. However, if a business flow requires consistent reads, lazy loading, locking, or entity updates, explicit transaction boundaries are necessary.

In particular, `UPDATE` or `DELETE` named queries are bulk DML operations; modifying the database requires an active transaction.

## 12. Can @NamedQuery Declare UPDATE and DELETE?

A named query contains **JPQL**, and JPQL supports bulk `UPDATE`/`DELETE` statements.

Example:

~~~java
@NamedQuery(
    name = "PurchaseOrder.cancelDrafts",
    query =
        "UPDATE PurchaseOrder o " +
        "SET o.status = :cancelled " +
        "WHERE o.status = :draft"
)
~~~

Executed with:

~~~java
int affected = em.createNamedQuery(
        "PurchaseOrder.cancelDrafts"
    )
    .setParameter("draft", OrderStatus.DRAFT)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .executeUpdate();
~~~

**Do not call `getResultList()` for bulk UPDATE/DELETE.** `executeUpdate()` returns the count of affected entities/rows per JPA semantics.

Important warnings:

- Bulk JPQL `UPDATE`/`DELETE` affects data directly and **does not automatically synchronize all managed instances** in the persistence context as individual entity updates do.
- It does not trigger entity lifecycle callbacks, cascades, or optimistic version checks the way normal managed entity updates do.
- A persistence context that already loaded affected entities can become **stale**.
- Consider `flush` before a bulk operation and `clear`/`refresh` afterward when needed, without blindly clearing unflushed work.
- Requires an active transaction and proper error rollback handling.

Therefore, a bulk DML named query is not an "equally safe faster version" of invoking domain methods on each entity. Use it only when you understand its impact on lifecycle callbacks and the persistence context.

## 13. How Do Named Queries Differ from Dynamic JPQL?

### 13.1. Named Query: Static Structure

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByCustomerAndStatus",
    query =
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.customer.id = :customerId " +
        "AND o.status = :status"
)
~~~

Both `customerId` and `status` predicates are fixed parts of the query structure. You can vary parameter **values**, but you cannot add or remove `WHERE` clauses via `setParameter`.

### 13.2. Dynamic JPQL: Condition-Dependent Structure

Consider a search screen with optional filters:

~~~text
customerId: provided or omitted
status:     provided or omitted
fromDate:   provided or omitted
search:     provided or omitted
~~~

When predicate combinations vary widely, your options are:

- Define several named queries for common, meaningful combinations.
- Use controlled dynamic JPQL assembling only application-controlled clauses while always binding data via parameters.
- Use the **Criteria API** or equivalent abstractions to construct dynamic conditions.
- Encapsulate query logic inside a dedicated repository.

Do not declare hundreds of named queries for every possible filter combination just to avoid Criteria API. Named queries work best for **frequently used queries with stable structure**.

### 13.3. Optional Condition Pattern in a Single Query

Sometimes people write:

~~~java
@NamedQuery(
    name = "PurchaseOrder.filter",
    query =
        "SELECT o FROM PurchaseOrder o " +
        "WHERE (:status IS NULL OR o.status = :status) " +
        "ORDER BY o.id DESC"
)
~~~

This is convenient for a small number of filters, but comes with trade-offs:

- All parameters must still be bound, including typed nulls.
- The query optimizer may find `OR` conditions harder to optimize than equivalent queries without `OR`.
- Does not scale cleanly across many optional predicates and optional joins.
- Null parameters sometimes require explicit type hints depending on provider/dialect.

**Named queries do not force you to turn every dynamic filter into `:param IS NULL OR ...`.** Choose based on clarity and actual performance.

## 14. Distinguishing @NamedQuery and @NamedNativeQuery

The two annotations look similar in name but use different query languages:

| Criterion | `@NamedQuery` | `@NamedNativeQuery` |
| --- | --- | --- |
| Language | **JPQL** | **Native SQL** |
| Uses Java entity names | Yes | No, uses SQL tables |
| Uses Java attribute names | Yes | No, uses SQL columns |
| Portability | Higher when written in standard JPQL | Depends on database/dialect |
| Result type | JPQL entity/scalar/DTO constructor | Can use entity `resultClass` or result set mapping |
| Best fit | Domain CRUD/queries over the entity model | Queries needing database-specific SQL, CTEs, dialect functions, etc. |

Named JPQL:

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByCode",
    query = "SELECT o FROM PurchaseOrder o " +
            "WHERE o.orderCode = :code"
)
~~~

Named native SQL:

~~~java
@NamedNativeQuery(
    name = "PurchaseOrder.nativeFindByCode",
    query =
        "SELECT o.* FROM purchase_orders o " +
        "WHERE o.order_code = ?",
    resultClass = PurchaseOrder.class
)
~~~

Invoking the named native query:

~~~java
List<PurchaseOrder> rows = em.createNamedQuery(
        "PurchaseOrder.nativeFindByCode",
        PurchaseOrder.class
    )
    .setParameter(1, code)
    .getResultList();
~~~

For portable native SQL, positional parameters are generally safer; **named parameters in native SQL are not uniformly supported across all JPA providers**. Rely on provider documentation if using special native syntax.

`resultClass = PurchaseOrder.class` requires selecting all columns needed to materialize the entity according to its mapping; never assume a native `SELECT` picking only two columns will build a valid full entity.

**Do not put SQL using physical table/column names into `@NamedQuery`.** If native SQL is needed, use `@NamedNativeQuery` or `createNativeQuery`.

## 15. Declaring Named Queries in XML Instead of Annotations

Beyond annotations, JPA supports **XML mapping metadata**, typically in `META-INF/orm.xml`. This is an option if you prefer centralizing JPQL outside Java source files or separating mapping metadata from entity classes.

Illustrative example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<entity-mappings
    xmlns="https://jakarta.ee/xml/ns/persistence/orm"
    version="3.1">

    <named-query name="PurchaseOrder.findAll">
        <query>
            <![CDATA[
                SELECT o FROM PurchaseOrder o
                ORDER BY o.id DESC
            ]]>
        </query>
    </named-query>

</entity-mappings>
~~~

This example targets Jakarta Persistence 3.1 metadata; the XML version and namespace must match your runtime persistence unit.

Notes:

1. Ensure the mapping file is discovered or registered in the persistence unit per configuration.
2. Do not declare duplicate named query names in both annotations and XML without understanding the specification and provider override/metadata rules.
3. The lookup name at call sites remains `PurchaseOrder.findAll`.
4. JPQL inside XML still uses Java entity/attribute names, not native SQL.
5. Pick annotations or XML per project conventions; there is no need to mix both arbitrarily.

For smaller apps or entity-centric queries, annotations are usually convenient. For systems separating metadata management, XML may fit well.

## 16. Should Every Query Live on the Entity?

Not necessarily. Named queries are metadata, while query invocation logic belongs in the data access layer.

A clean package layout might look like:

~~~text
src/main/java/com/example/shop/
    domain/
        Customer.java
        PurchaseOrder.java
        OrderStatus.java
    dto/
        OrderSummary.java
    repository/
        PurchaseOrderReader.java
    service/
        OrderSearchService.java
~~~

On `PurchaseOrder`: declare the metadata.

On `PurchaseOrderReader`: invoke the named query and encapsulate parameter binding:

~~~java
package com.example.shop.repository;

import com.example.shop.domain.OrderStatus;
import com.example.shop.domain.PurchaseOrder;
import com.example.shop.dto.OrderSummary;
import jakarta.persistence.EntityManager;
import java.util.List;

public final class PurchaseOrderReader {

    private final EntityManager em;

    public PurchaseOrderReader(EntityManager em) {
        this.em = em;
    }

    public List<PurchaseOrder> findByCustomerAndStatus(
            Long customerId,
            OrderStatus status,
            int offset,
            int limit) {

        if (customerId == null || status == null) {
            throw new IllegalArgumentException(
                "customerId and status are required");
        }
        if (offset < 0 || limit <= 0) {
            throw new IllegalArgumentException(
                "Invalid pagination arguments");
        }

        return em.createNamedQuery(
                "PurchaseOrder.findByCustomerAndStatus",
                PurchaseOrder.class
            )
            .setParameter("customerId", customerId)
            .setParameter("status", status)
            .setFirstResult(offset)
            .setMaxResults(limit)
            .getResultList();
    }

    public List<OrderSummary> summariesByStatus(
            OrderStatus status) {

        return em.createNamedQuery(
                "PurchaseOrder.summaryByStatus",
                OrderSummary.class
            )
            .setParameter("status", status)
            .getResultList();
    }

    public long countByStatus(OrderStatus status) {
        return em.createNamedQuery(
                "PurchaseOrder.countByStatus",
                Long.class
            )
            .setParameter("status", status)
            .getSingleResult();
    }
}
~~~

`PurchaseOrderReader` here is a plain class given an appropriately scoped `EntityManager` by the caller. In a real application, it can be a CDI or Spring-managed repository.

Benefits of a repository layer:

- Callers do not have to memorize exact query names or parameters.
- Provides a central place for validation, pagination, and result mapping.
- Prevents query names from scattering across services and controllers.
- Changing query internals does not automatically break service APIs.

**Never keep a shared `EntityManager` across multiple threads**. When using container-managed EntityManagers or dependency injection, follow the framework's lifecycle rules.

### 16.1. Query Name Constants

To avoid typos across multiple call sites, you can define constants:

~~~java
public final class OrderQueryNames {

    private OrderQueryNames() {
    }

    public static final String FIND_BY_CUSTOMER_AND_STATUS =
        "PurchaseOrder.findByCustomerAndStatus";

    public static final String COUNT_BY_STATUS =
        "PurchaseOrder.countByStatus";

    public static final String SUMMARY_BY_STATUS =
        "PurchaseOrder.summaryByStatus";
}
~~~

Usage:

~~~java
em.createNamedQuery(
    OrderQueryNames.FIND_BY_CUSTOMER_AND_STATUS,
    PurchaseOrder.class
);
~~~

Note: if a project defines constants yet still hardcodes names inside annotations, renaming can still drift out of sync. You can reference **compile-time constants** directly inside annotations if project conventions allow:

~~~java
@NamedQuery(
    name = OrderQueryNames.COUNT_BY_STATUS,
    query =
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.status = :status"
)
~~~

Java annotations require constant expressions. A `public static final String` initialized with a literal as above is a compile-time constant.

## 17. Named Queries in Spring Data JPA

Spring Data JPA can invoke JPA-defined named queries alongside derived method queries and Spring Data `@Query` annotations.

Repository example (assuming proper Spring Data JPA configuration):

~~~java
import com.example.shop.domain.OrderStatus;
import com.example.shop.domain.PurchaseOrder;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query(name = "PurchaseOrder.findByCustomerAndStatus")
    List<PurchaseOrder> findOrders(
        @Param("customerId") Long customerId,
        @Param("status") OrderStatus status
    );
}
~~~

`@Query` here is the **Spring Data JPA** annotation. `name` references the named query registered with JPA, whereas `@NamedQuery` on the entity is a **Jakarta Persistence** annotation.

Besides explicit naming, Spring Data also has conventions to resolve named queries by entity/method name when configured. To avoid relying on implicit naming during refactoring, you may prefer `@Query(name = "...")` depending on project design.

Do not confuse:

~~~java
@Query("SELECT o FROM PurchaseOrder o WHERE ...")
~~~

with:

~~~java
@Query(name = "PurchaseOrder.findByCustomerAndStatus")
~~~

The first declares inline JPQL directly on the repository method; the second references a **registered named query**.

### 17.1. When Are Named Queries Unnecessary in Spring Data?

If a method is simply:

~~~java
List<PurchaseOrder> findByStatus(OrderStatus status);
~~~

Spring Data can derive the query from the method name. For short predicates not reused outside Spring Data, adding a named query can introduce unnecessary indirection.

Consider named queries when:

- The JPQL is complex yet structurally stable.
- Multiple consumers share the same query.
- The project centralizes query metadata on entities or XML.
- A specific projection or join/fetch plan benefits from an explicit name.

Do not force every query into a `@NamedQuery` just out of habit—the mechanism is an architectural choice.

## 18. Handling Errors When Declaring and Calling Named Queries

### 18.1. Wrong Query Name

~~~java
em.createNamedQuery("PurchaseOrders.findByStatus");
~~~

If the actual name is `PurchaseOrder.findByStatus`, lookup can throw `IllegalArgumentException` because no matching named query exists.

Check:

- The name on `@NamedQuery(name = "...")`.
- The string passed to `createNamedQuery(...)`.
- Whether the persistence unit registers the entity holding the annotation.
- Whether `orm.xml`/metadata is configured properly.

### 18.2. Wrong Entity or Attribute Name in JPQL

Wrong:

~~~java
@NamedQuery(
    name = "PurchaseOrder.badQuery",
    query =
        "SELECT o FROM purchase_orders o " +
        "WHERE o.order_code = :code"
)
~~~

In JPQL, if the entity is `PurchaseOrder` and the field is `orderCode`, write:

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByCode",
    query =
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.orderCode = :code"
)
~~~

The provider may report the error while processing metadata at startup or later when the query is created/executed. **Do not assume every provider validates every named query at startup in the same way.**

### 18.3. Forgetting to Bind a Parameter

~~~java
em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", 42L)
    // Forgot :status.
    .getResultList();
~~~

The query requires two parameters, so both must be bound. Omitting one throws an exception upon execution.

### 18.4. Binding the Wrong Name or Type

~~~java
// Name does not exist in JPQL:
query.setParameter("state", OrderStatus.DRAFT);

// Type incompatible with the entity enum:
query.setParameter("status", 123);
~~~

Use the exact declared parameter name and a type compatible with the JPQL expression. When the query has `o.status = :status` and `status` is an enum, bind an `OrderStatus`.

### 18.5. Using an Incompatible `resultClass`

~~~java
em.createNamedQuery(
    "PurchaseOrder.countByStatus",
    PurchaseOrder.class
);
~~~

`COUNT` produces `Long`, not `PurchaseOrder`. Use `Long.class`.

Similarly, a constructor expression `new OrderSummary(...)` must pass `OrderSummary.class` when creating a typed query, rather than defaulting to the entity class holding the annotation.

### 18.6. Duplicate Query Names

Two `@NamedQuery` definitions with the same name in a persistence unit create a metadata conflict. Use naming conventions and avoid duplicating definitions across Java classes or XML.

### 18.7. `NoResultException` Is Not a Syntax Error

With `getSingleResult()`, an absent record throws `NoResultException`, which is an expected business outcome. It differs from JPQL syntax errors, missing parameters, or database connection failures. Keep these categories distinct so configuration bugs are never hidden.

## 19. Managing Changes and Refactoring Named Queries

A named query establishes a contract among its **name**, **JPQL**, **parameters**, and **result type**.

Contract example:

~~~text
Name:      PurchaseOrder.findByCustomerAndStatus
Result:    List<PurchaseOrder>
Params:    customerId: Long
           status: OrderStatus
Order:     createdAt DESC, id DESC
Predicate: customer.id = :customerId AND status = :status
~~~

When changing from a single `status` to a collection of statuses, update:

1. The JPQL in the named query.
2. Parameter names and types.
3. All `setParameter` call sites.
4. Corresponding repository/service methods.
5. Result handling and pagination rules.

If you keep the old name while changing semantics incompatibly, consumers can silently receive unexpected results. For breaking changes, consider introducing a new named query with a new name and migrating callers controllably.

### 19.1. Named Queries Do Not Replace Access Control

Example:

~~~jpql
SELECT o FROM PurchaseOrder o
WHERE o.customer.id = :customerId
~~~

If `customerId` arrives from client input, a caller might try another user's ID. Parameter binding **protects query structure from input**, not **authorization over data**.

The service must verify that the current user is permitted to read `customerId`, or ensure the query always filters by a trusted identity/tenant from the security context.

In multi-tenant systems, you may need:

~~~jpql
WHERE o.tenant.id = :tenantId
  AND o.customer.id = :customerId
~~~

`tenantId` must come from a trusted context; never treat client-supplied input as proof of tenant authorization.

### 19.2. Query Names Are Not SQL Constants Understood by the Database

Renaming `PurchaseOrder.findByStatus` does not directly touch the schema. The database has no knowledge of the named query name; it receives only the SQL generated by the provider at execution time.

Named queries also do not guarantee:

- Indexes exist for every filter condition.
- No N+1 problem occurs.
- Only authorized data is read.
- Cached results are always accurate.
- Queries do not increase lock contention.

Evaluate all of these at the mapping, database, transaction, and security layers.

## 20. Performance, Query Plans, and Caching

Some developers pick named queries thinking they are always faster than `createQuery(...)`. Keep the reality clear:

- The provider **may** parse/compile named JPQL and reuse metadata or query plans.
- Dynamic JPQL **may** also have its query plan cached by the provider depending on configuration.
- The final SQL still runs in the database.
- Predicate selectivity, indexes, joins, pagination, and cardinality usually dominate performance.
- Result caching (if any) is a separate feature and must be configured and evaluated independently.

Query example:

~~~jpql
SELECT o FROM PurchaseOrder o
WHERE o.customer.id = :customerId
  AND o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
~~~

An index to consider:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON purchase_orders (
    customer_id,
    status,
    created_at,
    id
);
~~~

This design is illustrative, not a universal prescription for every database. Always inspect actual SQL, query execution plans, table sizes, sort directions, data distribution, and workload.

### 20.1. Hints in Named Queries

JPA provides `@QueryHint` to declare query hints:

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByStatusHinted",
    query =
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.status = :status",
    hints = {
        @QueryHint(
            name = "jakarta.persistence.query.timeout",
            value = "3000"
        )
    }
)
~~~

This example uses the standard Jakarta Persistence timeout hint name (value in milliseconds per hint convention). **Support for individual hints varies across providers and databases**, and an unsupported hint may be ignored.

Do not clutter named queries with provider-specific hints without measurements or concrete operational requirements. On older `javax.persistence` runtimes, use the corresponding hint namespace.

### 20.2. Named Queries Are Not Immutable Native Prepared Statements

Never assume a named JPQL string is sent verbatim to the database or that the database keeps a prepared statement open forever for every call. The provider still translates JPQL into dialect-specific SQL, binds parameters, and applies flush modes, lock modes, and fetch plans.

To verify performance, observe actual SQL, logs, and metrics rather than guessing from annotation usage.

## 21. Named Queries and EntityManager Lifecycle

Example using an application-managed `EntityManager` with a resource-local transaction:

~~~java
import com.example.shop.domain.OrderStatus;
import com.example.shop.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import java.util.List;

public class OrderLookup {

    private final EntityManagerFactory emf;

    public OrderLookup(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public List<PurchaseOrder> findConfirmed(Long customerId) {
        EntityManager em = emf.createEntityManager();

        try {
            return em.createNamedQuery(
                    "PurchaseOrder.findByCustomerAndStatus",
                    PurchaseOrder.class
                )
                .setParameter("customerId", customerId)
                .setParameter("status", OrderStatus.CONFIRMED)
                .getResultList();
        } finally {
            em.close();
        }
    }
}
~~~

This snippet illustrates how to invoke a query. Once `em.close()` runs, returned entities become **detached** if no managing context remains; unloaded LAZY relationships cannot normally be traversed afterward.

If an API needs to return data over HTTP:

- Fetch the required DTO projection inside an appropriate transaction, or
- Load the required fetch plan and map to a DTO, or
- Design the service layer with appropriate transaction boundaries.

Do not rely on named queries to "keep alive" a persistence context. Named queries do not alter managed, detached, or lazy-loading rules.

### 21.1. One EntityManager, Multiple Named Query Invocations

~~~java
List<PurchaseOrder> drafts =
    em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.DRAFT)
    .getResultList();

List<PurchaseOrder> confirmed =
    em.createNamedQuery(
        "PurchaseOrder.findByCustomerAndStatus",
        PurchaseOrder.class
    )
    .setParameter("customerId", customerId)
    .setParameter("status", OrderStatus.CONFIRMED)
    .getResultList();
~~~

Both executions can return managed entities belonging to **the same persistence context**. JPA still maintains entity identity and can return the same managed instance if results point to the same entity.

This does not mean the query result list is an immutable cache or that `createNamedQuery` always skips the database. Persistence context identity caching and query execution are separate concepts.

## 22. Named Queries with Fetch Joins and N+1

If a query only selects orders:

~~~jpql
SELECT o FROM PurchaseOrder o
WHERE o.status = :status
~~~

and the code iterates:

~~~java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getEmail());
}
~~~

when `customer` is LAZY, the provider may issue extra `SELECT` statements for customers not yet in the persistence context, causing multiple queries.

A named query tailored for a screen needing customer data:

~~~java
@NamedQuery(
    name = "PurchaseOrder.findByStatusWithCustomer",
    query =
        "SELECT o FROM PurchaseOrder o " +
        "JOIN FETCH o.customer " +
        "WHERE o.status = :status " +
        "ORDER BY o.id DESC"
)
~~~

Choose this query when the feature genuinely needs the `customer` association. It can reduce extra queries, though it adds a join and loads more columns in the main query.

**Do not add `JOIN FETCH` to every named query just to "prevent N+1."** Fetch plans should match actual data access. With to-many collections and pagination, row multiplication requires extra care.

DTO projections are another option when only a few fields from `customer` are needed.

## 23. Scenario Exercises

### Exercise 1. Why Must Names Be Unique?

Two entities both declare:

~~~java
@NamedQuery(name = "findAll", query = "SELECT c FROM Customer c")
~~~

and:

~~~java
@NamedQuery(name = "findAll", query = "SELECT o FROM PurchaseOrder o")
~~~

**Answer:** Named queries have persistence-unit scope and are not automatically namespaced by class. Name them `Customer.findAll` and `PurchaseOrder.findAll` to avoid collisions.

### Exercise 2. Choosing Attribute Names in JPQL

Entity:

~~~java
@Column(name = "order_code")
private String orderCode;
~~~

Should you write `WHERE o.order_code = :code` inside `@NamedQuery`?

**Answer:** No, if the Java attribute is `orderCode`. JPQL uses `o.orderCode`, while `order_code` is the SQL column.

### Exercise 3. Querying Two Statuses with One Named Query

~~~jpql
SELECT o FROM PurchaseOrder o
WHERE o.status = :status
~~~

**Question:** Do you need two declarations to fetch DRAFT orders and then CONFIRMED orders?

**Answer:** No. Create two query objects or execute the same definition in separate calls, binding `OrderStatus.DRAFT` and `OrderStatus.CONFIRMED`.

### Exercise 4. Lookup by Email Returning No Results

Named query:

~~~jpql
SELECT c FROM Customer c WHERE c.email = :email
~~~

Code calls `getSingleResult()`, and no customer matches.

**Answer:** `NoResultException` can be thrown. If the business allows a customer not to exist, handle that specific case or use `getResultList()`; never catch all runtime exceptions and return null.

### Exercise 5. Counting Orders with the Wrong `resultClass`

~~~java
em.createNamedQuery(
    "PurchaseOrder.countByStatus",
    PurchaseOrder.class
);
~~~

**Answer:** Wrong result type. A `COUNT` query returns `Long`, so pass `Long.class`.

### Exercise 6. Switching Sort Order via a Parameter

A developer tries:

~~~jpql
SELECT o FROM PurchaseOrder o ORDER BY :sortField
~~~

and binds `sortField = "createdAt"`.

**Answer:** Parameters represent **values**, not JPQL attribute names. Define separate named queries for allowed sort orders, or use Criteria/dynamic queries with an allowlist.

### Exercise 7. Paginating When Multiple Orders Share `createdAt`

The named query only uses:

~~~jpql
ORDER BY o.createdAt DESC
~~~

**Answer:** Multiple orders can share the same timestamp, leaving ties non-deterministic. Adding `o.id DESC` makes pagination more stable. Under concurrent writes, offset pagination can still be affected by inserts/deletes between requests.

### Exercise 8. Needing a DTO Instead of an Entity

A screen only needs order code, customer email, and total amount.

**Answer:** Declare a named JPQL query with `SELECT new ...OrderSummary(...)` and invoke `createNamedQuery(name, OrderSummary.class)`. There is no need to load the full entity graph when a DTO meets the requirements.

### Exercise 9. Same Query Name Declared in Two Places

One query is declared in a Java annotation, and another with the same name is in `orm.xml`.

**Answer:** Check the JPA configuration's metadata override/collision rules rather than assuming both coexist independently. Avoid name collisions and choose one deliberate source of truth.

### Exercise 10. Bulk Update as a Named Query

A named query contains `UPDATE PurchaseOrder o SET o.status = :status ...`.

**Answer:** Execute with `executeUpdate()` inside a transaction. It is bulk DML and does not synchronize managed instances or lifecycle callbacks like ordinary per-entity updates; consider the state of the persistence context.

### Exercise 11. Spring Data `@Query` vs. JPA `@NamedQuery`

~~~java
@Query(name = "PurchaseOrder.findByCustomerAndStatus")
~~~

**Answer:** This is a Spring Data annotation referencing an already registered named query. `@NamedQuery` on the entity is what declares the actual JPQL under that name.

### Exercise 12. Are Named Queries Automatically Faster?

**Answer:** Not guaranteed. The provider may cache query plans, but performance primarily depends on generated SQL, indexes, joins, row counts, and workload. Observe the actual SQL rather than treating named queries as pre-cached results.

### Exercise 13. Binding an Enum

A `status` field uses `@Enumerated(EnumType.STRING)`. The query has `WHERE o.status = :status`.

**Answer:** Binding an `OrderStatus` value in JPQL is appropriate. There is no need to concatenate the SQL string `'CONFIRMED'` into the query.

### Exercise 14. Using a Query to Enforce Authorization by `customerId`

An API receives `customerId` from the URL and executes a named query to fetch orders.

**Answer:** Parameter binding prevents injecting input into JPQL syntax, **not unauthorized data access**. The service must verify `customerId` against the authenticated account or a trusted authorization policy.

## 24. When Should You Choose a Named Query?

A decision flow:

~~~text
          Is the query reused in multiple places?
                       |
              +--------+--------+
              |                 |
             Yes                No
              |                 |
              v                 v
       Is the JPQL         Simple one-off
     structure stable?        query?
          /     \                 |
        Yes      No               v
         |        |         createQuery or
         v        v        repository method
    @NamedQuery   Criteria /
    / XML         dynamic JPQL
         |
         v
   Choose clear name,
   unique in persistence unit
         |
         v
   Bind parameters + pick
   right TypedQuery result type
         |
         v
   Apply appropriate pagination /
   fetch plan / transaction
~~~

Use named queries when:

- The query has a **stable structure** and repeats in multiple places.
- You want centralized JPQL management to prevent diverging predicates.
- There are multiple parameters and a clear business name helps readability.
- You need to define a specific projection or fetch plan for a use case.
- The project already follows a convention of managing named queries via annotations or XML.

Consider alternatives when:

- The query is just a lookup by ID: `EntityManager.find` or repository `findById` usually suffices.
- Filter predicates vary dynamically: Criteria API or a query builder can be cleaner.
- A Spring Data repository method is simple enough to derive from its name.
- Native SQL is needed: `@NamedNativeQuery` fits better.
- Dynamic sorting is required across variable columns: you cannot replace `ORDER BY` structure using a bound string parameter.

## 25. Key Takeaways

- **`@NamedQuery` declares a static JPQL query with a dedicated name**; `@NamedQueries` groups multiple queries on one class.
- **Query names are scoped to the persistence unit**, not automatically namespaced by the entity holding the annotation. Use a convention like `EntityName.action` to prevent collisions.
- **`EntityManager.createNamedQuery(name, ResultClass.class)`** creates a typed query; `setParameter` supplies data per invocation.
- **JPQL uses Java entity and attribute names**, not physical SQL table/column names.
- **Declaring a named query does not execute it**; execution happens when `getResultList`, `getSingleResult`, or `executeUpdate` is called according to the query kind.
- **Result types must match**: entity, `Long` for `COUNT`, or a DTO class for `SELECT new ...`.
- **Pagination and hints** can be applied to the query object at runtime; watch out for stable `ORDER BY` clauses and to-many fetch joins.
- **`@NamedQuery` differs from `@NamedNativeQuery`**: one uses JPQL, the other uses native SQL.
- **Named queries do not automatically solve N+1, caching, security, or transactions**. Those require proper fetch plans, indexes, policies, and transaction boundaries.
- **Bulk `UPDATE`/`DELETE` named queries** still carry JPQL bulk DML limitations regarding managed entities, callbacks, and cascades.

Core principle: **name a stable JPQL structure so different parts of the application share one exact definition, while parameter values, pagination, and execution timing are decided per invocation**. Good design is not just adding `@NamedQuery`—it is picking clear names, keeping metadata consistent, and using typed queries inside a well-scoped data access layer.
