# Returning a Single Result, Optional Result, or List and Handling Cardinality Mismatches in Hibernate ORM

A Hibernate query can return **no records**, **exactly one record**, or **multiple records**. These three cases look simple, but the choice of result retrieval API determines how the program detects data errors, reports "not found", enforces uniqueness, paginates, and structures service-layer contracts.

Suppose a multi-tenant customer management system has the following requirements:

- Finding a customer by ID: the record may or may not exist.
- Finding a customer by an email guaranteed to be unique within the tenant: at most one result is expected.
- Finding customers by approximate name: multiple results may be returned.
- Retrieving the latest order for a customer: requires **the first element according to a defined order**, not an assertion that only one order exists.
- Counting total orders for pagination: an aggregate `count` query has different result-return rules than a query fetching entities.

Jakarta Persistence and Hibernate provide several ways to retrieve results:

- `getResultList()`: returns a list, typically an empty list when there are no results.
- `getSingleResult()`: requires exactly one result; throws `NoResultException` when none exists, and `NonUniqueResultException` when multiple exist.
- `getSingleResultOrNull()`: in supported Jakarta Persistence versions, returns `null` when none exists but still throws an error if multiple exist.
- `uniqueResult()` / `uniqueResultOptional()`: Hibernate-native APIs for a single unique result, with semantics and support depending on the version.
- `Optional<T>`, `List<T>`, `Page<T>`, `Slice<T>`: contracts commonly used in the repository/service layer, especially when integrating with Spring Data JPA.

This lesson focuses on **cardinality—the number of results a query is allowed to return**. Define the cardinality according to business semantics first, then choose the API that reflects it. Avoid catching exceptions to mask duplicate data, avoid `setMaxResults(1)` when uniqueness should be verified, and avoid using `list.size()` as the total element count of an entire paginated result.

---

## 1. Cardinality Is Part of the Query Contract

Requirements can be classified into four groups:

| Business contract | Valid number of results | Example | How the result should be represented |
|---|---:|---|---|
| **Required to be exactly one** | 1 | Entity details that must exist for the next step | Entity/DTO, or a business exception when missing |
| **Optional, but must not be duplicated** | 0 or 1 | Looking up an account by unique key | `Optional<T>` or nullable result |
| **May have multiple** | 0 to N | List of a customer's orders | `List<T>`, `Page<T>`, `Slice<T>` |
| **Pick one element by order** | 0 or 1 **selected from N** | Latest order | Query with `ORDER BY` and a result limit |

The second and fourth groups are not the same.

For example, if a customer has 10 orders:

- "Does this customer have a unique order?" → the answer is **no**.
- "What is this customer's latest order?" → can still return **one** valid order after sorting.

If you use a "get the first element" query as a substitute for checking uniqueness, the application may hide duplicate data that ought to be detected.

### 1.1. Decision Diagram

```text
What result does the use case need?
            |
      +-----+-------------------------+
      |                               |
Exactly one needed?              Multiple possible?
      |                               |
      v                               v
  getSingleResult()               getResultList()
      |                          or Page / Slice
      |
      +-- 0 records -> Not found (NoResultException)
      +-- 1 record -> OK
      +-- >1 records -> Cardinality violation

If 0 or 1 are both valid:
      getSingleResultOrNull() (supported APIs)
      or uniqueResultOptional()
      or a helper reading at most 2 rows

If selecting the latest record among many:
      Fixed ORDER BY + setMaxResults(1)
      then handle empty / single-element list
```

### 1.2. Cardinality Can Differ Across Use Cases for the Same Entity

`Customer` is a single entity, yet its queries do not share the same contract:

```java
findById(id);                // 0..1 by primary key
findByEmailAndTenant(...);   // Expected 0..1
findByNameContaining(...);   // 0..N
findNewestActiveCustomer();  // Pick 1 from a potentially multi-row set
countActiveCustomers();      // A single COUNT value
```

Do not use the same "get first result" utility method for every case.

## 2. Illustrative Entity Model

Consider a multi-tenant CRM system with customers and orders:

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_tenant_normalized_email",
        columnNames = {"tenant_id", "normalized_email"}
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private UUID tenantId;

    @Column(name = "normalized_email", nullable = false)
    private String normalizedEmail;

    @Column(nullable = false)
    private String displayName;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public UUID getTenantId() {
        return tenantId;
    }

    public String getNormalizedEmail() {
        return normalizedEmail;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

The order entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(nullable = false)
    private String status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {}

    public UUID getId() {
        return id;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getStatus() {
        return status;
    }
}
```

Assume the `customers` table has an actual unique constraint on `(tenant_id, normalized_email)` in the database, managed by appropriate migrations or DDL. Annotations help describe mapping intent but do not replace verifying the production schema.

This model helps distinguish:

- ID is the primary key, so there is at most one customer per ID at the database level.
- Email must be normalized and combined with the tenant to ensure domain uniqueness.
- One customer has multiple orders, so queries for orders must return a list or pick one by ordering.

## 3. getResultList(): Contract for 0 to N Results

`getResultList()` is used when a query can return multiple rows:

```java
List<Customer> customers = em.createQuery("""
    select c
    from Customer c
    where c.tenantId = :tenantId
    order by c.displayName, c.id
    """, Customer.class)
    .setParameter("tenantId", tenantId)
    .getResultList();
```

If there are no matching customers, the result is an **empty list**, not `null`.

Therefore:

```java
if (customers.isEmpty()) {
    // No matching records.
}

for (Customer customer : customers) {
    // Process each result.
}
```

There is no need to write:

```java
if (customers != null) {
    // Usually a redundant check for getResultList().
}
```

### 3.1. Why Is an Empty List Better Than Null?

For "find multiple results", having no data is typically a successful outcome: "there are 0 elements". An empty list enables:

- Iterating with `for` without null checks.
- Mapping to DTOs easily.
- Returning a clear JSON `[]`.
- Distinguishing a successful query with no data from a query error.

A repository method can return:

```java
public List<CustomerSummary> findActiveCustomers(UUID tenantId) {
    return em.createQuery("""
        select new com.example.CustomerSummary(c.id, c.displayName)
        from Customer c
        where c.tenantId = :tenantId
        order by c.displayName, c.id
        """, CustomerSummary.class)
        .setParameter("tenantId", tenantId)
        .getResultList();
}
```

Assume `CustomerSummary` is a record/DTO already defined by the application with a matching constructor.

### 3.2. getResultList() Does Not Limit Size Automatically

A query may return 100 or 1,000,000 records. `List<T>` does not mean the entire result is suitable to load into memory all at once.

If the list can be large:

- Use pagination with `setFirstResult` and `setMaxResults`.
- Return `Page` or `Slice` in the Spring Data layer when appropriate.
- Use ID/chunk queries or streaming with proper Session lifecycle management for large-scale processing.
- Prefer DTO projections when only a few columns are needed.

Choosing 0..N cardinality does not mean you must load all N rows.

## 4. getSingleResult(): When Exactly One Result Is Required

Example of finding a customer by tenant and normalized email:

```java
Customer customer = em.createQuery("""
    select c
    from Customer c
    where c.tenantId = :tenantId
      and c.normalizedEmail = :normalizedEmail
    """, Customer.class)
    .setParameter("tenantId", tenantId)
    .setParameter("normalizedEmail", normalizedEmail)
    .getSingleResult();
```

`getSingleResult()` expresses that "the query must have exactly one result". Calling it does not magically eliminate the 0-result or multi-result cases.

### 4.1. Three Possible Outcomes

| Result count per query semantics | `getSingleResult()` | Meaning |
|---:|---|---|
| 0 | Throws `NoResultException` | Not found |
| 1 | Returns object/scalar | Correct cardinality |
| More than 1 | Throws `NonUniqueResultException` | Query result is not unique |

Example of handling the not-found case:

```java
import jakarta.persistence.NoResultException;

public Customer requireCustomer(
        UUID tenantId,
        String normalizedEmail) {

    try {
        return em.createQuery("""
            select c
            from Customer c
            where c.tenantId = :tenantId
              and c.normalizedEmail = :email
            """, Customer.class)
            .setParameter("tenantId", tenantId)
            .setParameter("email", normalizedEmail)
            .getSingleResult();
    } catch (NoResultException ex) {
        throw new CustomerNotFoundException(
            tenantId,
            normalizedEmail
        );
    }
}
```

`CustomerNotFoundException` is an application-defined business exception. Do not catch `NonUniqueResultException` and convert it into "not found" as well; that is a different data or query-condition error.

### 4.2. getSingleResult() Does Not Require an Entity Type

You can retrieve a scalar:

```java
String email = em.createQuery("""
    select c.normalizedEmail
    from Customer c
    where c.id = :id
    """, String.class)
    .setParameter("id", customerId)
    .getSingleResult();
```

Or a DTO:

```java
CustomerSummary summary = em.createQuery("""
    select new com.example.CustomerSummary(
        c.id, c.displayName
    )
    from Customer c
    where c.id = :id
    """, CustomerSummary.class)
    .setParameter("id", customerId)
    .getSingleResult();
```

The cardinality of the **query result**, not solely the root entity, determines the method's behavior.

## 5. NoResultException: Is Not Found an Error or a Valid Outcome?

`NoResultException` is a Jakarta Persistence exception, typically thrown by `getSingleResult()` when a query returns no results.

What must be decided before coding:

- If the entity **must exist** for the business operation, not finding it is an error that should be translated into an appropriate exception.
- If the lookup **may legitimately find nothing**, do not force callers to rely on exceptions as the normal control-flow path. Use a nullable/`Optional` result instead.

### 5.1. Case Where Existence Is Required

For example, a detail endpoint by ID:

```java
public CustomerDetail getRequiredCustomer(Long id) {
    Customer c = em.find(Customer.class, id);

    if (c == null) {
        throw new CustomerNotFoundException(id);
    }

    return toDetail(c);
}
```

For primary keys, `EntityManager.find()` returns the entity or `null`, which is usually simpler than JPQL `getSingleResult()`.

### 5.2. Case Where Not Finding Anything Is Normal

For example, checking whether a customer has registered an email yet:

```java
Optional<Customer> customer = findByEmail(
    tenantId,
    normalizedEmail
);

if (customer.isPresent()) {
    // Customer already exists.
} else {
    // No customer yet.
}
```

There is no need to treat "not yet registered" as a technical exception.

### 5.3. Exact Exception Depends on the API

Do not confuse:

- `EntityManager.find(T.class, id)`: returns `null` if no entity exists for the primary key.
- `getSingleResult()`: throws `NoResultException` when the query returns no results.
- `getResultList()`: returns an empty list when none exists.
- `Optional.empty()`: a Java API representation of absent data; it does not by itself indicate whether the data is unique.

Method contracts should be clear so callers do not have to guess.

## 6. NonUniqueResultException: Multiple Results When Only One Is Allowed

Example of looking up an email with a query missing `tenantId`:

```java
Customer c = em.createQuery("""
    select c
    from Customer c
    where c.normalizedEmail = :email
    """, Customer.class)
    .setParameter("email", normalizedEmail)
    .getSingleResult();
```

If the same email is valid across multiple tenants, the query may return multiple `Customer` rows and Hibernate/JPA raises `NonUniqueResultException`.

This is usually not a "Hibernate bug". It indicates that **the single-result query contract does not match the actual dataset**.

### 6.1. Classifying Root Causes

Common reasons include:

1. `WHERE` is missing a tenant, owner, or status condition.
2. The database lacks a required unique constraint.
3. Duplicate data already exists from imports/migrations.
4. Email/username is not normalized consistently.
5. Joining a collection multiplies result rows.
6. A grouped query (`group by`) returns multiple groups.
7. The data legitimately allows multiple records, but the method chose the wrong contract.

Diagnose the cause before deciding how to handle it.

### 6.2. Do Not Catch the Error and Silently Pick the First Element

Anti-pattern:

```java
try {
    return query.getSingleResult();
} catch (NonUniqueResultException ex) {
    return query.setMaxResults(1)
                .getResultList()
                .get(0);
}
```

Problems:

- Duplicate data continues to exist undetected.
- Without a stable `ORDER BY`, the "first record" can change.
- The query may belong to a sensitive business operation (accounts, permissions, payments).
- If the records belong to different tenants, it may cause data leakage or acting on the wrong record.
- Re-executing the query may also observe a different state under concurrent changes.

If you genuinely want to select one element according to an ordering, model that use case from the beginning. If the business key must be unique, fix the predicates and data constraints.

### 6.3. Exceptions Do Not Replace Unique Constraints

`getSingleResult()` detects multiple results **on read**; it does not prevent two concurrent transactions from inserting duplicates prior to the query.

If the business requires uniqueness, you need a unique index/constraint in the database, combined with proper key normalization and conflict handling on insert.

## 7. getSingleResultOrNull(): When Both 0 and 1 Are Valid

Newer Jakarta Persistence versions provide `getSingleResultOrNull()` (e.g., Jakarta Persistence 3.2); actual support must be checked against your Jakarta Persistence dependency and Hibernate provider version.

Example:

```java
Customer customer = em.createQuery("""
    select c
    from Customer c
    where c.tenantId = :tenantId
      and c.normalizedEmail = :email
    """, Customer.class)
    .setParameter("tenantId", tenantId)
    .setParameter("email", normalizedEmail)
    .getSingleResultOrNull();
```

Intended semantics:

- No results → `null`.
- Exactly one result → returns the result.
- Multiple results → must still raise a cardinality error, typically `NonUniqueResultException`.

This is not an alias for `setMaxResults(1)`; it does not allow ignoring duplicate data.

### 7.1. Converting to Optional

At the API layer, this can be adapted:

```java
public Optional<Customer> findByEmail(
        UUID tenantId,
        String email) {

    Customer customer = em.createQuery("""
        select c from Customer c
        where c.tenantId = :tenantId
          and c.normalizedEmail = :email
        """, Customer.class)
        .setParameter("tenantId", tenantId)
        .setParameter("email", email)
        .getSingleResultOrNull();

    return Optional.ofNullable(customer);
}
```

This is a clean choice when 0..1 is valid and the query projection is a non-null entity.

### 7.2. When the Project Uses an Older Jakarta Persistence Version

If the API does not yet have `getSingleResultOrNull()`, do not copy code that fails to compile in your project. You can:

- Use `getSingleResult()` and catch `NoResultException` specifically.
- Use Hibernate-native `uniqueResultOptional()` if supported by your version.
- Use `getResultList()` limited to at most two results to check cardinality intentionally.

Each approach carries trade-offs in portability, overhead, and contract expressiveness.

## 8. Building an Optional Helper on Older JPA APIs

A common helper:

```java
public Optional<Customer> findByEmail(
        UUID tenantId,
        String email) {

    TypedQuery<Customer> query = em.createQuery("""
        select c
        from Customer c
        where c.tenantId = :tenant
          and c.normalizedEmail = :email
        """, Customer.class);

    query.setParameter("tenant", tenantId);
    query.setParameter("email", email);

    try {
        return Optional.of(query.getSingleResult());
    } catch (NoResultException ex) {
        return Optional.empty();
    }
}
```

Important: **only catch `NoResultException`** if 0 results is a normal outcome. Let `NonUniqueResultException` propagate to the data-error handling layer, or translate it into a meaningful domain exception without hiding the fact that multiple records exist.

### 8.1. Do Not Catch Generic PersistenceException

Do not write:

```java
try {
    return Optional.of(query.getSingleResult());
} catch (PersistenceException ex) {
    return Optional.empty();
}
```

Because `PersistenceException` can cover connection failures, mapping errors, syntax errors, timeouts, constraint violations, non-unique results, and many other errors. Turning all of them into "not found" causes the application to return wrong data and mask operational failures.

### 8.2. Do Not Use Null as a Duplicate-Data Signal

`Optional.empty()` means "no value present"; it does not mean "two values exist so we did not know which to pick". If a query guarantees at most one row and encounters two, that is a violation that must be handled.

## 9. Checking Cardinality with a Max-Two-Element List

If you do not want exceptions for the 0-result case and do not depend on newer APIs, you can read at most **two** results to distinguish 0, 1, and at least 2.

```java
public Optional<Customer> findUniqueByEmail(
        UUID tenantId,
        String email) {

    List<Customer> rows = em.createQuery("""
        select c
        from Customer c
        where c.tenantId = :tenant
          and c.normalizedEmail = :email
        """, Customer.class)
        .setParameter("tenant", tenantId)
        .setParameter("email", email)
        .setMaxResults(2)
        .getResultList();

    if (rows.isEmpty()) {
        return Optional.empty();
    }

    if (rows.size() > 1) {
        throw new DuplicateCustomerEmailException(
            tenantId,
            email
        );
    }

    return Optional.of(rows.get(0));
}
```

`DuplicateCustomerEmailException` is an application-defined exception type.

### 9.1. Why Limit to Two, Not One?

With `setMaxResults(2)`:

- Empty result → 0.
- One-element result → 1.
- Two-element result → proves there are **at least two**, enough to reject uniqueness.

There is no need to load thousands of rows just to verify "more than one".

### 9.2. Applicability Conditions

This approach is reliable when **each result element corresponds to one logical object being checked**. If the query joins a collection and multiplies the root, two result items might represent the same logical entity.

Design the query over unique keys/IDs or use `select distinct` with appropriate semantics; avoid combining the two-element check directly with collection fetch joins and pagination.

### 9.3. Not a Replacement for Database Constraints

The two-result check only detects existing data on read. Another transaction can still insert a duplicate after the query if the database lacks a unique constraint. This is a read-side check, not a write-time data integrity guarantee.

## 10. Hibernate Native: uniqueResult() and uniqueResultOptional()

When using Hibernate `Session` or native query APIs, methods like the following may be available:

```java
import org.hibernate.Session;
import org.hibernate.query.Query;

Session session = em.unwrap(Session.class);

Query<Customer> query = session.createQuery("""
    select c
    from Customer c
    where c.tenantId = :tenant
      and c.normalizedEmail = :email
    """, Customer.class);

query.setParameter("tenant", tenantId);
query.setParameter("email", email);

Optional<Customer> result = query.uniqueResultOptional();
```

Hibernate-native methods typically follow this intent:

- No results → empty `Optional`.
- One unique result → `Optional` containing the result.
- Multiple non-unique results → corresponding Hibernate exception.

`uniqueResult()` is the variant that returns the entity or `null` when no result exists in supported Hibernate APIs.

### 10.1. Advantages and Trade-offs

Advantage: directly expresses 0..1 without catching `NoResultException`.

Trade-offs:

- Depends on Hibernate APIs, not portable across JPA providers.
- Method names, query types, and specific exceptions may differ across Hibernate generations.
- Does not enforce a unique constraint in the database by itself.

When an application intentionally targets Hibernate, this can be a fitting solution. When portability is desired, prefer the Jakarta Persistence API available in your target version or a controlled JPA helper.

### 10.2. Do Not Confuse uniqueResultOptional() with firstResult

`uniqueResultOptional()` does not mean "pick an arbitrary first row". It still expresses the requirement for a unique single result. If you truly want "nearest/latest", sort and limit the results explicitly.

## 11. Spring Data JPA: Optional, List, Page, Slice

Spring Data JPA lets you express the result-retrieval contract directly in the repository return type.

Example:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    Optional<Customer> findByTenantIdAndNormalizedEmail(
        UUID tenantId,
        String normalizedEmail
    );

    List<Customer> findByTenantIdAndDisplayNameContainingIgnoreCase(
        UUID tenantId,
        String text
    );

    Page<Customer> findByTenantId(
        UUID tenantId,
        Pageable pageable
    );
}
```

General behavior:

- `Optional<Customer>`: suited for queries expecting 0..1.
- `List<Customer>`: 0..N, empty list when none exists.
- `Page<Customer>`: one page of data plus metadata on total elements and total pages via a count mechanism.
- `Slice<Customer>`: a slice of data and an indicator of whether a next slice exists, usually without requiring a total count.

### 11.1. Optional Does Not Automatically Pick One Row on Duplicates

If a repository method returns `Optional<Customer>` but the query finds multiple `Customer` rows, Spring Data JPA typically throws a result-size error (for example `IncorrectResultSizeDataAccessException` after exception translation/provider handling), rather than picking a random row.

The exact exception name may depend on the Spring Data version, JPA provider, and exception translation.

### 11.2. Derived Queries Can Carry Different Meanings

`findByEmail(...)` and `findFirstByEmailOrderByCreatedAtDesc(...)` express two different contracts:

```java
Optional<Customer> findByTenantIdAndNormalizedEmail(
    UUID tenantId,
    String email
);

Optional<Customer> findFirstByTenantIdAndDisplayNameOrderByCreatedAtDescIdDesc(
    UUID tenantId,
    String name
);
```

The first method expects at most one match by business key. The second selects one result ordered by creation time and ID from a potentially multi-row set.

### 11.3. getById/getReferenceById Is Not an Optional Lookup

In Spring Data JPA, methods like `getReferenceById` obtain a reference/proxy rather than guaranteeing an immediate `SELECT` to verify existence. Accessing the proxy when no row exists can fail later with an exception.

If you need to verify "exists or not" immediately in a use case, `findById` usually expresses that intent more clearly.

## 12. "Fetch One Latest Record" Is Not a Uniqueness Requirement

Suppose a user asks for "the most recent order".

Query:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.customer.id = :customerId
    order by o.createdAt desc, o.id desc
    """, PurchaseOrder.class)
    .setParameter("customerId", customerId)
    .setMaxResults(1)
    .getResultList();

Optional<PurchaseOrder> latest =
    orders.stream().findFirst();
```

Here:

- There may be 100 orders.
- The query intentionally **selects 1 by order**.
- `setMaxResults(1)` is used intentionally.
- You do not conclude that the customer only has one order.

### 12.1. Why Is ORDER BY Necessary?

If the query only says:

```java
em.createQuery("""
    select o from PurchaseOrder o
    where o.customer.id = :customerId
    """, PurchaseOrder.class)
    .setParameter("customerId", customerId)
    .setMaxResults(1)
    .getResultList();
```

the database has no obligation to pick the same row across runs. When execution plans, indexes, or concurrent writes change, the "first row" may differ.

If the criterion is latest, add:

```sql
order by o.createdAt desc, o.id desc
```

`id` serves as a tie-breaker when two orders share the same `createdAt`, producing a more deterministic order. If the ID type is unsuitable for business ordering, choose another stable secondary key.

### 12.2. When Is setMaxResults(1) Wrong?

It is wrong when you need to:

- Ensure an email is unique.
- Check whether two active subscriptions exist simultaneously.
- Detect a duplicate payment reference.
- Protect ownership by a business key.
- Detect duplicate data introduced by migration.

In those use cases, limiting to 1 can mask data errors.

## 13. What Does getSingleResult() Combined with setMaxResults(1) Mean?

Example:

```java
PurchaseOrder latest = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.customer.id = :customerId
    order by o.createdAt desc, o.id desc
    """, PurchaseOrder.class)
    .setParameter("customerId", customerId)
    .setMaxResults(1)
    .getSingleResult();
```

This retrieves a single row already capped by the query. It **no longer verifies uniqueness across the entire set prior to limiting**.

If there are no orders, `getSingleResult()` can still throw `NoResultException`. If there are multiple orders, `setMaxResults(1)` caps the query result to one, so you should not rely on `NonUniqueResultException` to detect multiple underlying orders.

If 0 results is valid, retrieving a list limited to one or using an appropriate nullable method is clearer.

### 13.1. Do Not Use a Generic First-Row Helper for Unique Lookups

A helper might exist:

```java
public static <T> Optional<T> firstOrEmpty(
        TypedQuery<T> query) {

    List<T> rows =
        query.setMaxResults(1).getResultList();

    return rows.isEmpty()
        ? Optional.empty()
        : Optional.ofNullable(rows.get(0));
}
```

This helper is only valid for **first-row semantics**. Do not name it `findUnique` or use it for email/username lookups where uniqueness must be enforced.

## 14. Duplicate SQL Rows Do Not Mean Duplicate Logical Entities

A major source of confusion is joining a to-many association.

For example, an order with three lines:

```text
Order#A
  Line#1
  Line#2
  Line#3
```

Query:

```sql
select o
from PurchaseOrder o
join o.lines l
where o.id = :id
```

At the SQL level, the database may produce three rows because one order joins three lines.

```text
SQL result:
    order A + line 1
    order A + line 2
    order A + line 3
```

In the ORM, these three rows may all point to **a single entity identity `PurchaseOrder#A`**.

### 14.1. getResultList() May Contain Duplicate References

With a regular join query, the root result list may contain the same entity multiple times depending on query/provider semantics. However, in Hibernate 6, queries with a **collection JOIN FETCH** have root entity results deduplicated in memory by Hibernate; exact details still depend on the query and version.

Therefore, do not assume "three SQL rows" means "three distinct `PurchaseOrder` entities"; conversely, do not assume every join query on every provider automatically deduplicates.

### 14.2. SELECT DISTINCT

If a use case needs non-duplicate root entities:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select distinct o
    from PurchaseOrder o
    join o.lines l
    where l.product.id = :productId
    """, PurchaseOrder.class)
    .setParameter("productId", productId)
    .getResultList();
```

`distinct` states the intent to select unique root entities per result semantics. The generated SQL and how the ORM handles `distinct` may vary by provider, version, and projection type.

### 14.3. Do Not Conclude Data Corruption Before Checking the JOIN

A `NonUniqueResultException` when looking up a `PurchaseOrder` by ID might stem from join/selection multiplicity in the query, even when the `purchase_orders` table has no duplicate primary keys.

Diagnostics should determine:

- Does the query select a root entity, tuple, or scalar?
- Does a join multiply rows?
- Does the query use `distinct` or a fetch join?
- How does the Hibernate version handle duplicate roots?
- Are there actually multiple distinct entity IDs?

### 14.4. Avoid Combining Pagination Directly with Collection Fetch Joins

`setMaxResults(1)` on a query that fetch-joins a collection may force Hibernate to paginate in memory or apply special rules; database-level pagination over joined rows can truncate a root's child lines.

If you need to retrieve one latest order **with all its lines**, split it:

1. Query to select the ID of the latest order.
2. Query by that ID and fetch lines/product according to plan.
3. Map to DTO inside the transaction.

## 15. When Verifying Logical Root Uniqueness, Query at the Right Level

For instance, a customer has many orders; you need to find a customer by email, but the query joins orders to filter by status:

```sql
select c
from Customer c
join c.orders o
where c.tenantId = :tenant
  and c.normalizedEmail = :email
  and o.status = 'PAID'
```

A `Customer` with three paid orders can produce multiple joined rows even though there is only one logical `Customer`. If the business question is "does the customer have a paid order?", using `exists` can match the intent better:

```java
Customer customer = em.createQuery("""
    select c
    from Customer c
    where c.tenantId = :tenant
      and c.normalizedEmail = :email
      and exists (
          select 1
          from PurchaseOrder o
          where o.customer = c
            and o.status = 'PAID'
      )
    """, Customer.class)
    .setParameter("tenant", tenantId)
    .setParameter("email", email)
    .getSingleResult();
```

`exists` does not multiply the `Customer` root due to related orders. If the `Customer` has no paid orders, the query returns no results; choose `Optional`/no-result handling based on the use case.

### 15.1. When You Only Need to Know Whether a Record Exists

You do not need to load the entire entity:

```java
Long count = em.createQuery("""
    select count(c)
    from Customer c
    where c.tenantId = :tenant
      and c.normalizedEmail = :email
    """, Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("email", email)
    .getSingleResult();

boolean exists = count > 0;
```

In some cases, a query selecting ID limited to 1 is also suitable for checking existence and may be cheaper than counting all matches; the choice should be based on indexes, query plans, and semantics. There is no need to call `getSingleResult()` on an entity just to check if a row exists.

## 16. Count Queries: One Result Even When No Rows Match

With an aggregate query without `GROUP BY`:

```java
Long total = em.createQuery("""
    select count(c)
    from Customer c
    where c.tenantId = :tenant
      and c.displayName like :pattern
    """, Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("pattern", pattern)
    .getSingleResult();
```

If no `Customer` matches, an aggregate SQL `COUNT` normally returns **one row with value 0**.

This differs from:

```java
Customer customer = em.createQuery("""
    select c
    from Customer c
    where c.id = :id
    """, Customer.class)
    .setParameter("id", id)
    .getSingleResult();
```

The second query throws `NoResultException` when there are no matching rows.

### 16.1. COUNT Usually Returns Long

In JPQL, `COUNT` returns a `Long` value:

```java
Long total = em.createQuery("""
    select count(o)
    from PurchaseOrder o
    """, Long.class)
    .getSingleResult();
```

Do not assume `Integer` by default or cast from `Object` without checking the result type. When converting to `int`, consider the risk of exceeding the 32-bit limit on large datasets.

### 16.2. COUNT(column) Differs from COUNT(*)

In SQL, `COUNT(column)` does not count rows where `column` is `NULL`. In JPQL, `count(o)` counts the corresponding root entities; `count(l.id)` counts non-null values of the property across the join.

Example:

```sql
select c.id, count(o.id)
from Customer c
left join c.orders o
group by c.id
```

For a customer with no orders yet, `count(o.id)` is 0. Using `count(c)` in a `LEFT JOIN` with multiple orders may count post-join rows and produce a number greater than 1 for the same customer.

### 16.3. GROUP BY Changes Cardinality

Query:

```sql
select o.status, count(o)
from PurchaseOrder o
group by o.status
```

returns **one result per status group**. If there are three statuses, the query can return three tuples.

Therefore, `getSingleResult()` on this query is inappropriate unless `WHERE`/`HAVING` guarantees exactly one group.

If a query has `GROUP BY` and no groups match, it may return **zero rows**, unlike a `COUNT` aggregate without `GROUP BY` which normally returns 0.

## 17. SUM, AVG, MIN, MAX, and Null Values

Not every aggregate returns 0 on an empty input set.

Example of total revenue:

```java
BigDecimal total = em.createQuery("""
    select sum(o.totalAmount)
    from PurchaseOrder o
    where o.customer.id = :customerId
      and o.status = 'PAID'
    """, BigDecimal.class)
    .setParameter("customerId", customerId)
    .getSingleResult();
```

When there are no matching orders, `SUM` normally returns **`NULL`**, not 0.

Here there is one aggregate row whose value is null; thus you may receive `null` from `getSingleResult()` **without `NoResultException` being thrown**.

### 17.1. COALESCE for a Default Sum of 0

You can express this as:

```java
BigDecimal total = em.createQuery("""
    select coalesce(
        sum(o.totalAmount),
        :zero
    )
    from PurchaseOrder o
    where o.customer.id = :customerId
    """, BigDecimal.class)
    .setParameter("zero", BigDecimal.ZERO)
    .setParameter("customerId", customerId)
    .getSingleResult();
```

Keep the type consistent with the field and the provider/dialect's aggregate output.

### 17.2. Aggregate Semantics Table When There Are No Inputs

| Expression, without GROUP BY | Result when no rows match |
|---|---|
| `count(o)` | Usually `0L` |
| `sum(o.amount)` | Usually `null` |
| `avg(o.amount)` | Usually `null` |
| `min(o.amount)` | Usually `null` |
| `max(o.amount)` | Usually `null` |

### 17.3. Scalar Null and "No Rows" Are Two Different Meanings

If a query is `select c.nickname` and the field is nullable, a row with a `NULL` nickname can produce a single result whose value is `null`. A nullable API might not distinguish between:

1. No result row.
2. One result row whose scalar value is null.

If the business needs to tell them apart, select an entity/tuple with an ID or use another query, rather than applying `Optional.ofNullable` to a scalar and inferring no record exists.

## 18. A Result Page and Total Element Count Are Two Separate Concepts

Suppose there are 20,000 matching orders, while the UI is displaying page 3 with 25 records.

Query:

```java
List<PurchaseOrder> pageRows = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.customer.id = :customerId
    order by o.createdAt desc, o.id desc
    """, PurchaseOrder.class)
    .setParameter("customerId", customerId)
    .setFirstResult(50)
    .setMaxResults(25)
    .getResultList();
```

`pageRows.size()` is only **the number of elements in the received page**. It is not the total number of matching orders for the entire query.

### 18.1. Computing the Total with a Separate COUNT Query

```java
Long total = em.createQuery("""
    select count(o)
    from PurchaseOrder o
    where o.customer.id = :customerId
    """, Long.class)
    .setParameter("customerId", customerId)
    .getSingleResult();
```

For the total to match the list, the `COUNT` query must keep **the exact same filter conditions**. If the list query filters by status/date/tenant while the count query omits a condition, the paginated UI will report an incorrect total.

### 18.2. An Empty Page Does Not Prove the Total Is 0

If `offset` exceeds the total number of rows, the current page can be empty even though the database still has records on earlier pages.

For example, there are 67 orders and the client requests offset 200. `getResultList()` returns an empty list, but the total `count` is still 67.

### 18.3. OFFSET Is the Number of Skipped Elements, Not the Page Number

`setFirstResult(50)` means skipping the first 50 result items according to the query's ordering. If page numbers are 0-based and page size = 25, the offset is normally `pageNumber * pageSize`.

Check for integer overflow or cap page size when accepting parameters from clients.

## 19. COUNT with JOIN Can Be Multiplied

Suppose each `PurchaseOrder` has multiple `OrderLine` items. List query:

```sql
select distinct o
from PurchaseOrder o
join o.lines l
where l.product.id = :productId
```

The goal is to get **distinct orders** that contain a given product.

A common wrong count:

```sql
select count(o)
from PurchaseOrder o
join o.lines l
where l.product.id = :productId
```

If an order has three lines for the same product, it can be counted three times.

Counting by logical roots:

```java
Long totalOrders = em.createQuery("""
    select count(distinct o.id)
    from PurchaseOrder o
    join o.lines l
    where l.product.id = :productId
    """, Long.class)
    .setParameter("productId", productId)
    .getSingleResult();
```

Or use `EXISTS` to avoid multiplying the root:

```sql
select count(o)
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.product.id = :productId
)
```

### 19.1. Do Not Copy FETCH JOIN into the Count Query

`JOIN FETCH` serves to load associations for entity results. A count query returns a scalar `Long`, not an owning entity to fetch into.

A count query like `select count(o) ... join fetch o.lines` is usually invalid or meaningless per query semantics. Use regular `JOIN`, `EXISTS`, or `count(distinct ...)` according to the goal.

### 19.2. Count Distinct Has a Cost

`COUNT(DISTINCT ...)` can incur overhead to deduplicate values, depending on indexes, cardinality, and query plans. `EXISTS` can express the existence intent directly and avoid row multiplication in some cases, though it is not guaranteed to be faster on every DB.

Measure the execution plan against real data.

## 20. Spring Data Page and Slice

Spring Data JPA commonly uses:

```java
Page<PurchaseOrder> findByCustomerId(
    Long customerId,
    Pageable pageable
);
```

`Page<T>` includes metadata such as:

- `getContent()`: elements of the current page.
- `getNumberOfElements()`: number of elements in the current page.
- `getTotalElements()`: total matching elements per the count mechanism.
- `getTotalPages()`: total number of pages derived from total elements and page size.
- `hasNext()`: whether a next page exists per the metadata.

### 20.1. Page Is Not Free

To determine the total number of elements, Spring Data may need a **separate count query** in addition to the page data query. In certain cases the framework optimizes away the count if sufficient information is available, so do not assume every `Page` always issues only one `SELECT`.

If the count query involves `JOIN`, `DISTINCT`, `GROUP BY`, or complex native SQL, verify that the generated/declared count query has the right semantics.

### 20.2. Slice When You Only Need to Know If Another Page Exists

`Slice<T>` typically only needs to fetch enough elements to determine whether a next page exists, e.g., `pageSize + 1`, rather than computing the full total N.

Suitable for:

- Infinite scroll.
- "Load more" lists.
- APIs that do not display total page counts.
- Large datasets where counting is expensive.

However, `Slice` does not provide the total record count as `Page` does.

### 20.3. List with Pageable Has No Total

A repository method returning `List<T>` with a `Pageable` parameter can apply limits/paging, yet the result is still just a `List`. There is no total element count or full metadata unless the application computes it separately.

Return types should reflect the UI contract, not mere coding convenience.

## 21. Pagination Requires a Stable Order

If paginating without `ORDER BY`:

```java
query.setFirstResult(50).setMaxResults(25);
```

the database may return rows in a different order when indexes, plans, or concurrent inserts change. Two pages can end up duplicating or skipping elements.

Example:

```sql
order by o.createdAt desc, o.id desc
```

Adding a unique tie-breaker makes the ordering deterministic when multiple orders share the same timestamp.

### 21.1. Offset Pagination Is Still Affected by Mutating Data

Even with a stable `ORDER BY`, if a new order is inserted before the next page's position between two requests, offset pagination can still observe duplicated or skipped elements.

When iterating through a large dataset chronologically, consider keyset pagination:

```sql
where o.createdAt < :lastCreatedAt
   or (
       o.createdAt = :lastCreatedAt
       and o.id < :lastId
   )
order by o.createdAt desc, o.id desc
```

This query assumes the sort fields and ID type have comparison semantics compatible with Hibernate/dialect. With nullable fields or complex sorting, the keyset predicate must be designed carefully.

### 21.2. Count Query and Page Query May Observe Two Different Snapshots

If the count and list queries execute as two SQL statements in an environment with concurrent writes, they may observe different states depending on transaction isolation.

A UI showing a total of 100 while the last page reaches 99 or 101 records is not necessarily a Hibernate bug; data may have changed between the two queries. If an exact snapshot is required, choose the appropriate transaction/isolation strategy.

## 22. When a Query Expects One Result but the Database Returns Many: Where to Fix?

There are three layers to address:

**Layer 1 — Query:** add filter conditions matching the business scope.

```sql
where c.tenantId = :tenantId
  and c.normalizedEmail = :email
```

**Layer 2 — Database:** create a unique constraint/index on the business key.

```sql
ALTER TABLE customers
ADD CONSTRAINT uk_customer_tenant_normalized_email
UNIQUE (tenant_id, normalized_email);
```

**Layer 3 — Application:** translate duplicate/constraint conflicts into meaningful errors while logging/recording metrics to investigate legacy data.

Not every query requires a unique constraint. For example, customer display names are allowed to be duplicated; do not add a unique index just to make a `getSingleResult()` method work.

### 22.1. Case Normalization and Collation

Should `A@example.com` and `a@example.com` be considered identical? The domain must define this clearly:

- Normalize before saving/querying.
- Use a `normalized_email` column.
- Choose appropriate collation/functional indexes if needed.
- Determine whether `NULL` is allowed.
- Determine whether uniqueness is global or per-tenant.

Do not rely on `lower(c.email) = lower(:email)` in queries while placing the unique constraint on an incompatible case-sensitive column, as that can allow duplicates under the application's semantics.

### 22.2. Soft Delete and Unique Constraints

If a customer is soft-deleted, the business may want to allow re-registering the old email or keep it permanently reserved. That is a business decision.

Some databases support filtered/conditional unique indexes, e.g., only on non-deleted rows; syntax and semantics vary across DBs. If used, mappings, queries, and migrations must align.

## 23. Check-Then-Insert Does Not Prevent Race Conditions

A common flow:

```java
if (findByEmail(tenantId, email).isEmpty()) {
    em.persist(new Customer(...));
}
```

Two transactions can both observe that the email does not exist yet and then both insert.

```text
Transaction A                  Transaction B
-------------                  -------------
findByEmail -> empty           findByEmail -> empty
persist Customer               persist Customer
commit                         commit
```

Without a unique constraint, both can commit and create a duplicate. With a unique constraint, one transaction succeeds and the other receives a constraint violation/exception on flush or commit.

### 23.1. Takeaways on Uniqueness

- Unique query: **checks data on read**.
- Unique constraint: **protects data under concurrent writes**.
- Optimistic locking: detects entity version conflicts within the scope of updates.
- Transaction isolation/locks: support other invariants via DB mechanisms.

No `getSingleResult()` call can replace the remaining three layers of protection.

### 23.2. Handling Write Errors in the Proper Transaction

When an insert hits a unique violation, the transaction may become rollback-only or the persistence context may no longer be fit to continue. Do not catch a `PersistenceException` after a failed flush and continue using the same `EntityManager` as if nothing happened.

If retry is needed, open a new unit of work under an idempotency policy, or return an "email already exists" message derived from properly classified constraint exceptions.

## 24. JPA Exceptions and Transaction Rollback

Under Jakarta Persistence semantics, `NoResultException` and `NonUniqueResultException` from `getSingleResult()` **do not automatically require the persistence provider to mark the active transaction as rollback-only**.

This differs from many other persistence errors that can render a transaction unsafe.

However, in a Spring application:

```java
@Transactional
public Customer load(UUID tenantId, String email) {
    return query.getSingleResult();
}
```

If an unchecked exception escapes a method wrapped by a `@Transactional` proxy, the Spring transaction interceptor may trigger a rollback according to its default rules, even though the JPA exception itself did not mark the transaction rollback-only.

### 24.1. Distinguishing the Two Decision Layers

1. **JPA provider**: whether the exception automatically marks the transaction rollback-only per spec.
2. **Transaction manager/framework**: whether an exception escaping an application service causes the transaction to roll back.

Therefore, do not conclude "NoResultException always rolls back" or "NoResultException never rolls back" while ignoring framework integration.

### 24.2. Handle No-Result Inside the Repository/Service When Valid

If not finding a record is part of normal flow, return `Optional` at the repository boundary to avoid letting unnecessary exceptions pass through the transaction interceptor.

If not finding a record must signal a business error, translate the exception intentionally and let the transaction boundary handle it consistently.

### 24.3. NonUniqueResultException Is an Abnormal Signal

Even if JPA does not mark rollback automatically, duplicate data in a use case requiring uniqueness is typically a business/data error and should not silently allow the transaction to continue a sensitive action based on an arbitrary row.

## 25. Optional Does Not Replace Business Validation

`Optional<Customer>` only represents presence/absence of a value. It does not tell you:

- Whether the customer has permission to access the resource.
- Whether the customer is active or locked.
- Whether the customer belongs to the right tenant.
- Whether the email has been verified.
- Whether the customer is soft-deleted.

Example:

```java
Customer customer = repository
    .findByTenantIdAndNormalizedEmail(tenantId, email)
    .filter(Customer::isActive)
    .orElseThrow(() -> new CustomerUnavailableException());
```

`isActive` and the exception are illustrative domain APIs that must be implemented. Access control checks must also be enforced according to the appropriate security model.

### 25.1. Do Not Call Optional.get() Without Checking

```java
Customer c = repository.findById(id).get();
```

If empty, this throws `NoSuchElementException` lacking business context. Instead use:

```java
Customer c = repository.findById(id)
    .orElseThrow(() -> new CustomerNotFoundException(id));
```

Or `ifPresent`/`map`/`orElse` when missing data is genuinely valid.

### 25.2. Optional Should Not Be Abused as an Entity Field

`Optional` is suited for method return types. Using `Optional` as a JPA entity field or a DTO/serialization field can introduce mapping and API issues; it is usually unnecessary.

## 26. When Querying Entities but the Caller Only Needs One Attribute

Suppose the UI only needs the customer's name by ID.

Approach 1 — load the entity:

```java
Customer c = em.find(Customer.class, id);
String name = c == null ? null : c.getDisplayName();
```

Approach 2 — scalar projection:

```java
List<String> names = em.createQuery("""
    select c.displayName
    from Customer c
    where c.id = :id
    """, String.class)
    .setParameter("id", id)
    .setMaxResults(2)
    .getResultList();
```

Approach 3 — DTO projection:

```java
CustomerLabel label = em.createQuery("""
    select new com.example.CustomerLabel(
        c.id, c.displayName
    )
    from Customer c
    where c.id = :id
    """, CustomerLabel.class)
    .setParameter("id", id)
    .getSingleResult();
```

Depending on need:

- Load the entity if you need domain behavior or managed state.
- Use scalar/DTO if you only need a read model.
- Use a projection with an ID or tuple to distinguish a null field from no-result when needed.
- Do not load large collections just to read one simple field.

## 27. Avoiding N+1 When Processing Lists

`getResultList()` returns a list of entities, yet associations may remain lazy.

Example:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o from PurchaseOrder o
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", "SUBMITTED")
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getDisplayName());
}
```

If the `customer` association is not yet loaded, reading it inside a loop can trigger many extra `SELECT` statements (N+1), depending on caching and the number of distinct customers.

Solutions:

- `JOIN FETCH` for appropriate to-one associations.
- `EntityGraph` on the query/repository method.
- Direct DTO projection with the needed `JOIN`.
- Batch fetching if suitable for the workload.

Choosing the right list cardinality still requires a sound fetch plan. If entities are mapped to DTOs after the transaction closes, `LazyInitializationException` may occur.

### 27.1. Do Not Return an Unprepared Entity Graph to JSON

A controller returning `List<PurchaseOrder>` may cause the serializer to traverse lazy associations outside a transaction. Map to DTOs inside the service transaction using an appropriate fetch plan.

### 27.2. Do Not Fetch Every Collection When Paginating

Fetching multiple to-many collections at once can cause Cartesian products or Hibernate's `MultipleBagFetchException`. For paginated results, it is usually better to fetch IDs/DTOs first and then load needed associations in batches.

## 28. Result Streams: When Are They Appropriate?

Jakarta Persistence provides `getResultStream()` in supported versions. Hibernate also offers streaming/scrolling APIs depending on the version.

Example:

```java
try (java.util.stream.Stream<Customer> stream =
        em.createQuery("""
            select c
            from Customer c
            where c.tenantId = :tenant
            order by c.id
            """, Customer.class)
        .setParameter("tenant", tenantId)
        .getResultStream()) {

    stream.forEach(this::processCustomer);
}
```

Streaming can be useful when processing large result sets, provided you understand:

- Not every provider streams database rows in the same way.
- JDBC cursors/connections/transactions may need to remain open throughout processing.
- Entities can still accumulate in the persistence context when using a stateful `Session`.
- The stream must be closed as required for resource-backed APIs.
- For large batches, keyset/chunk processing can be safer than keeping a very long transaction open.

### 28.1. findFirst() on a Stream Does Not Verify Uniqueness

```java
Optional<Customer> customer =
    query.getResultStream().findFirst();
```

This is "get the first element"; it does not guarantee the query has only one result. If you only want one record by order, put `ORDER BY` and a limit in the query so the database does not have to send excessive rows. If uniqueness is required, use cardinality-checking APIs or logic.

## 29. TypedQuery, Query, Tuple, and Object[]: "One Result" Can Be a Complex Row

`getSingleResult()` returns **one result item**. This item can be:

- An entity.
- A scalar such as `Long`/`String`/`BigDecimal`.
- A DTO.
- A `Tuple`.
- An `Object[]` containing multiple projection items.

Example of a single tuple result:

```java
Object[] row = em.createQuery("""
    select c.id, c.displayName
    from Customer c
    where c.id = :id
    """, Object[].class)
    .setParameter("id", id)
    .getSingleResult();

Long customerId = (Long) row[0];
String customerName = (String) row[1];
```

One result row with two columns **is still a single result item**. `NonUniqueResultException` occurs when the query returns multiple result items, not because a single result item has multiple fields.

### 29.1. Tuple When You Want Aliases

```java
import jakarta.persistence.Tuple;

Tuple row = em.createQuery("""
    select c.id as id, c.displayName as name
    from Customer c
    where c.id = :id
    """, Tuple.class)
    .setParameter("id", id)
    .getSingleResult();

Long idValue = row.get("id", Long.class);
String nameValue = row.get("name", String.class);
```

`Tuple` avoids hardcoded indexes in `Object[]`, while the result remains subject to standard 0/1/N cardinality.

### 29.2. Typed Queries Help Catch Type Errors

`em.createQuery(hql, Customer.class)` makes the result contract clearer than a raw `Query`. With native SQL or dialect-specific functions, actual scalar types still need to be verified in integration tests.

## 30. Native SQL and Result Cardinality

Native SQL can be used as follows:

```java
List<?> rows = em.createNativeQuery("""
    select id, normalized_email
    from customers
    where tenant_id = :tenantId
    """)
    .setParameter("tenantId", tenantId)
    .getResultList();
```

`getResultList`/`getSingleResult` on native queries follow corresponding cardinality concepts, but:

- Queries rely on physical table/column names.
- Scalar/`Object[]` results require mapping/type verification.
- Native SQL does not automatically apply domain rules.
- SQL `JOIN`s can multiply rows.
- `LIMIT 1`/`FETCH FIRST` syntax is SQL or dialect-specific when written directly in SQL.
- Database query plans and indexes govern performance.

If a native query returns one row due to `LIMIT 1`, that likewise **does not prove logical uniqueness**.

### 30.1. Avoid Projections That Mislead Expectations

A query `select email from ...` can return two rows with the exact same email string. Even though the Java values are identical, the query still has multiple result rows per SQL semantics without `DISTINCT`.

If you want unique values, consider `select distinct email`. If you want a unique **entity**, specify the proper unique key and primary keys.

## 31. Layering Error Handling Across the Architecture

A maintainable design distinguishes four kinds of outcomes:

1. **Not found**: valid absence or domain not-found.
2. **Multiple results when uniqueness is required**: data integrity/cardinality violation.
3. **Technical query failure**: connection, timeout, syntax, mapping, database error.
4. **Access denied**: authorization/tenant scoping, which must not be arbitrarily lumped together with the first three.

Service example:

```java
@Transactional(readOnly = true)
public CustomerProfile getProfile(
        UUID tenantId,
        String normalizedEmail) {

    Customer customer = repository
        .findByTenantIdAndNormalizedEmail(
            tenantId,
            normalizedEmail
        )
        .orElseThrow(
            () -> new CustomerNotFoundException()
        );

    authorizationService.checkCanView(customer);

    return mapper.toProfile(customer);
}
```

The service/exception/DTO types are application-defined. The repository handles the 0..1 query; the service converts empty into not-found; authorization is applied separately.

### 31.1. Do Not Log Sensitive Data Recklessly

When encountering a duplicate email, log the tenant ID, correlation ID, and appropriate identifiers instead of printing the entire entity/PII. Logging an entity with lazy associations can also trigger N+1 queries or `LazyInitializationException`.

### 31.2. Do Not Turn Every Error into HTTP 404

HTTP 404 may fit when a resource does not exist. `NonUniqueResultException` may represent a server-side/data-integrity failure requiring alerts and remediation, not a "not found" case. Exact HTTP status codes depend on the API contract, but error classification should be accurate.

## 32. Repository Example Covering All Three Cardinality Shapes

A plain JPA repository:

```java
import jakarta.persistence.*;
import java.util.*;

public class CustomerQueries {

    private final EntityManager em;

    public CustomerQueries(EntityManager em) {
        this.em = em;
    }

    // At most one entity by business key.
    public Optional<Customer> findUnique(
            UUID tenantId,
            String normalizedEmail) {

        try {
            Customer customer = em.createQuery("""
                select c
                from Customer c
                where c.tenantId = :tenant
                  and c.normalizedEmail = :email
                """, Customer.class)
                .setParameter("tenant", tenantId)
                .setParameter("email", normalizedEmail)
                .getSingleResult();

            return Optional.of(customer);
        } catch (NoResultException ex) {
            return Optional.empty();
        }
    }

    // List that may be empty.
    public List<Customer> findByName(
            UUID tenantId,
            String prefix,
            int offset,
            int limit) {

        String pattern = prefix + "%";

        return em.createQuery("""
            select c
            from Customer c
            where c.tenantId = :tenant
              and c.displayName like :pattern
            order by c.displayName, c.id
            """, Customer.class)
            .setParameter("tenant", tenantId)
            .setParameter("pattern", pattern)
            .setFirstResult(offset)
            .setMaxResults(limit)
            .getResultList();
    }

    // Select one latest customer from a potentially multi-row set.
    public Optional<Customer> findLatest(UUID tenantId) {
        List<Customer> rows = em.createQuery("""
            select c
            from Customer c
            where c.tenantId = :tenant
            order by c.createdAt desc, c.id desc
            """, Customer.class)
            .setParameter("tenant", tenantId)
            .setMaxResults(1)
            .getResultList();

        return rows.stream().findFirst();
    }

    // Total number of customers for the tenant.
    public long count(UUID tenantId) {
        return em.createQuery("""
            select count(c)
            from Customer c
            where c.tenantId = :tenant
            """, Long.class)
            .setParameter("tenant", tenantId)
            .getSingleResult();
    }
}
```

Notes:

- `findUnique` does not catch `NonUniqueResultException`.
- `findByName` uses paging and does not assume `getResultList()` returns the entire dataset.
- `findLatest` intentionally uses `ORDER BY` + limit.
- `count` returns a single `Long` result.
- Validate `offset ≥ 0` and `limit` within allowed bounds at the service/API layer; the example assumes validated inputs.
- For user-supplied patterns, `%`/`_` characters may be interpreted as wildcards; if the business intends a literal prefix, escape them according to the applicable JPQL/dialect rules.

## 33. Manual Result Page Example

DTO:

```java
public record CustomerPageResult(
    List<CustomerSummary> items,
    long total,
    int offset,
    int limit
) {}
```

Query service:

```java
@Transactional(readOnly = true)
public CustomerPageResult listCustomers(
        UUID tenantId,
        String prefix,
        int offset,
        int limit) {

    String pattern = prefix + "%";

    List<CustomerSummary> items = em.createQuery("""
        select new com.example.CustomerSummary(
            c.id, c.displayName
        )
        from Customer c
        where c.tenantId = :tenant
          and c.displayName like :pattern
        order by c.displayName, c.id
        """, CustomerSummary.class)
        .setParameter("tenant", tenantId)
        .setParameter("pattern", pattern)
        .setFirstResult(offset)
        .setMaxResults(limit)
        .getResultList();

    Long total = em.createQuery("""
        select count(c)
        from Customer c
        where c.tenantId = :tenant
          and c.displayName like :pattern
        """, Long.class)
        .setParameter("tenant", tenantId)
        .setParameter("pattern", pattern)
        .getSingleResult();

    return new CustomerPageResult(
        items,
        total,
        offset,
        limit
    );
}
```

Steps:

1. List query has stable ordering and page limits.
2. Count query has the corresponding filter conditions.
3. Use `getResultList()` for `items`.
4. Use `getSingleResult()` for `COUNT`.
5. Never use `items.size()` as `total`.

This is a simple manual pagination implementation. For queries with complex joins, appropriate `count distinct` or `exists` is required; for concurrently changing datasets, count and list may not reflect the same snapshot unless isolation guarantees it.

## 34. When Should You Skip Computing Total Count?

Counting an entire dataset can sometimes be very expensive:

- Large tables.
- Filters involving multiple joins.
- Complex permission predicates.
- `DISTINCT`/`GROUP BY`.
- Queries over rapidly changing data.
- Infinite-scroll APIs that do not display a total.

If the UI only needs "is there a next item?", you can fetch `pageSize + 1` elements:

```java
List<CustomerSummary> rows = em.createQuery("""
    select new com.example.CustomerSummary(
        c.id, c.displayName
    )
    from Customer c
    where c.tenantId = :tenant
    order by c.id
    """, CustomerSummary.class)
    .setParameter("tenant", tenantId)
    .setFirstResult(offset)
    .setMaxResults(pageSize + 1)
    .getResultList();

boolean hasNext = rows.size() > pageSize;

List<CustomerSummary> content = hasNext
    ? new ArrayList<>(rows.subList(0, pageSize))
    : rows;
```

This avoids the count query but **does not provide an exact total**. It corresponds to the `Slice` concept and remains subject to offset pagination limitations. In production, validate `pageSize`, handle large numbers/overflow, and choose a stable order.

## 35. When to Use EXISTS Instead of COUNT?

If you only need to check whether at least one record exists, you can use:

```java
boolean exists = !em.createQuery("""
    select c.id
    from Customer c
    where c.tenantId = :tenant
      and c.normalizedEmail = :email
    """, Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("email", email)
    .setMaxResults(1)
    .getResultList()
    .isEmpty();
```

In some complex queries, using JPQL `exists` inside another predicate can be more suitable:

```sql
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.product.id = :productId
)
```

### 35.1. EXISTS and Uniqueness Are Different

Existence answers "is there at least one?". It **does not verify at most one**.

If duplicates must be detected, `COUNT` can provide the exact count; a helper fetching at most two result items is also enough to verify more than one in certain queries.

### 35.2. Performance Has No Absolute Rule

`COUNT` may have to process many rows; a `SELECT ID` limited to 1 can stop early with a suitable index. However, SQL optimizers and dialects optimize them differently.

Do not choose based on a blanket belief that "COUNT is always slower than EXISTS" or vice versa; measure the query plan on real data.

## 36. Diagnosing "Expected One Result, Found N"

When encountering an exception such as:

```text
jakarta.persistence.NonUniqueResultException:
    Query did not return a unique result
```

or the corresponding Hibernate-native/Spring exception, check in order:

1. **Use-case expectation:** is uniqueness truly needed, or did you actually want newest/first/list?
2. **WHERE:** are tenant, status, `deletedAt`, owner, and full business keys included?
3. **Database:** is the proper unique constraint/index in place?
4. **Actual data:** are there multiple distinct entity IDs, or just multiple rows from a join?
5. **JOIN:** does a to-many association multiply the results?
6. **Projection:** does the query select a root entity, tuple, or scalar?
7. **Aggregate:** does the query have `GROUP BY` producing multiple groups?
8. **Provider/version:** how does the Hibernate version handle duplicate roots/fetch joins?
9. **Pagination:** did `setMaxResults`/offset alter the cardinality?
10. **Concurrency:** did two transactions insert duplicates due to a missing DB constraint?
11. **Soft delete:** are hidden/deleted records excluded properly?
12. **Email normalization:** does query comparison match the DB's uniqueness semantics?

Do not blame Hibernate for returning incorrect results before knowing whether the issue is duplicate **result rows** or duplicate **domain entities**.

## 37. Testing Result-Count Boundaries

An integration test suite should cover:

### 37.1. Zero Results

- `getResultList()` returns an empty list.
- `getSingleResult()` throws `NoResultException`.
- `getSingleResultOrNull()`, if supported by the API, returns `null`.
- Repository `Optional<T>` returns empty.
- `COUNT` without `GROUP BY` returns 0.

### 37.2. Exactly One Result

- `getSingleResult()` returns the expected entity/DTO/scalar.
- `Optional<T>` contains the value.
- `getResultList()` contains one element.
- Null scalar fields are tested according to their own semantics.

### 37.3. Multiple Results

- Unique queries raise a cardinality error rather than returning the first element.
- List queries return the expected elements according to paging.
- Latest queries return the properly ordered element.
- Queries with `GROUP BY` are handled as lists when multiple groups exist.

### 37.4. Duplicates Caused by Joins

- One `Order` has multiple `Lines`.
- The join query generates multiple SQL rows.
- Verify `distinct`/`exists` or the redesigned query returns the expected logical entities.
- Verify Hibernate version behavior if using collection fetch joins.

### 37.5. Uniqueness and Concurrent Inserts

- The unique constraint actually exists in the test schema.
- Two inserts with the same business key cannot both succeed when the constraint forbids it.
- The application handles conflicts at the proper transaction boundary.

### 37.6. Pagination

- Full first page, partial last page, offset past the total.
- Records with identical sort fields but different IDs.
- `count` matches the exact same filters.
- To-many joins do not multiply the count.
- Under concurrently mutating data, confirm that snapshot semantics are acceptable.

Tests should run on a database/dialect close to production when uniqueness collation, `NULL`s, indexing, isolation, or pagination semantics are critical.

## 38. Common Pitfalls Table

| Pitfall | Consequence | Fix |
|---|---|---|
| Using `getSingleResult()` for searches that may return multiple | `NonUniqueResultException` | Use `List`/`Page` or fix the domain contract |
| Catching every exception and returning `Optional.empty` | Masks DB, mapping, and duplicate errors | Handle only the appropriate no-result case |
| Catching `NonUnique` and picking first | Masks duplicate data; unstable behavior | Fix predicates/constraints or define true first-row semantics |
| Using `setMaxResults(1)` to "guarantee uniqueness" | Fails to detect remaining rows | Do not limit to 1 when verifying uniqueness |
| Using `findFirst()` without `ORDER BY` | Unstable row selection | Add `ORDER BY` + tie-breaker |
| Using `Optional` for queries intended to return many | Incompatible cardinality | `List`/`Page`/`Slice` |
| Treating an empty list as null | Unnecessary null checks; cluttered code | Use `isEmpty()` |
| Using `list.size()` as total page count | Wrong total pages | Corresponding `COUNT` query or `Page` |
| Counting roots with `count(o)` across a collection join | Inflated total | `COUNT DISTINCT` or `EXISTS` |
| Copying `JOIN FETCH` into the count query | Wrong semantics/invalid query | Count separately without `FETCH` |
| Assuming `COUNT` with no rows throws `NoResult` | Wrong exception handling | `COUNT` usually returns 0 |
| Assuming `SUM` with no rows returns 0 | `NullPointerException` or wrong sum | `COALESCE`/nullable handling |
| Confusing scalar `NULL` with no result row | Misses existing records | Select an entity/tuple with an ID |
| Treating duplicate SQL rows as duplicate entities | Misdiagnosis | Inspect joins, identity, and `DISTINCT` |
| Missing DB unique constraint | Race conditions create duplicates | Schema constraint on the business key |
| Forgetting tenant/soft-delete predicates | Returns wrong or excess records | Scope queries explicitly and test |
| Paginating without `ORDER BY` | Duplicate/skipped results across pages | Stable sorting |
| Directly paginating collection fetch joins | Row multiplication/in-memory pagination | Two-phase IDs → fetch graph |
| Returning lazy entities to controllers | N+1/`LazyInitializationException` | Map to DTOs inside the transaction |
| Failing to distinguish `Page` and `Slice` | Extra count queries or missing required totals | Choose based on UI requirements |

## 39. Practice Exercises

### Exercise 1 — Choosing an API for Email per Tenant

Use case: email is normalized and unique within a tenant; it may not exist yet.

**Recommendation:** repository returns `Optional<Customer>`, using `getSingleResultOrNull` or a helper catching `NoResultException`; do not mask `NonUniqueResultException`. The database must have an appropriate unique constraint.

### Exercise 2 — Finding the Newest Account

Use case: a tenant can have multiple accounts, and only the most recently created account is needed.

**Recommendation:** `ORDER BY createdAt DESC, id DESC` + `setMaxResults(1)`. Do not use a unique-result API to assert only one account exists.

### Exercise 3 — Total Orders on a Page

A page contains 25 orders, while the database has 1,000 matching orders.

**Question:** What does `pageRows.size()` return? **Answer:** the number of rows in the current page, typically 25. To obtain the total of 1,000, use a count query or `Page` metadata.

### Exercise 4 — Joining Three Order Lines

An `Order` has three `OrderLines`. The query `select o from PurchaseOrder o join o.lines l` can generate three SQL rows for one `Order`.

**Question:** Does the database contain three `Order` entities? **No.** Distinguish root entity identity from join row multiplication; use `distinct`/`exists` if a unique root list is required.

### Exercise 5 — Empty SUM

There are no paid orders, and the query is `select sum(o.totalAmount) ...`.

**Question:** Is `NoResultException` thrown? **Not necessarily.** An aggregate without `GROUP BY` normally returns one row with a `NULL` value; use `coalesce` if 0 is desired.

### Exercise 6 — Detecting Duplicates Without Loading Everything

A use case checks whether a business key has 0, 1, or multiple matches, but the JPA API lacks `getSingleResultOrNull`.

**Recommendation:** `getResultList()` with `setMaxResults(2)`, classifying 0/1/2, provided the query items reflect the logical entities being checked. This is a read-side check, not a replacement for constraints.

### Exercise 7 — Exceptions and Transactions

`getSingleResult()` throws `NoResultException` inside a `@Transactional` method.

**Question:** Do JPA and Spring always handle rollback identically? **No.** The JPA spec states that no-result/non-unique does not automatically mark rollback-only; the Spring interceptor may roll back if an unchecked exception escapes a transactional method per Spring's rules.

## 40. Workflow for Choosing a Result-Retrieval Method

Before writing a repository method, verify:

1. **Business cardinality:** 0, 1, 0..1, or 0..N?
2. **Are you selecting "first/latest" or checking "unique"?** Do not conflate them.
3. **Lookup key:** primary key or business key? Is there a unique constraint at the right scope?
4. **Filter parameters:** are tenant, owner, active/deleted, and date/status predicates all present?
5. **Result structure:** entity, scalar, DTO, tuple, or aggregate?
6. **JOIN cardinality:** is there a to-many join multiplying rows?
7. **GROUP BY:** does the query return one aggregate row or one row per group?
8. **Null semantics:** does a scalar `NULL` differ from the no-result case?
9. **Not found:** is empty valid or a business exception?
10. **Unexpected multiple results:** should this alert and fix data, or simply use a list contract?
11. **Ordering:** if taking the first row, are `ORDER BY` and a tie-breaker included?
12. **Paging:** is a total count needed, or only `hasNext`?
13. **Count query:** does it apply the same filters and appropriate `distinct`/`exists`?
14. **Fetch plan:** does the caller need lazy associations? Are there N+1 or collection-fetch pagination issues?
15. **Transaction:** are queries/scalars/DTOs handled within the right boundary?
16. **Performance:** does the query have good indexes, size limits, and execution plans?
17. **Concurrency:** if uniqueness is a write invariant, is it protected by a DB constraint?
18. **Tests:** are 0, 1, 2, many, join duplicates, and last-page cases covered?

Choosing the API is the final step of cardinality design, not a starting point that substitutes for thinking about the data.

## 41. Key Takeaways

- **`getResultList()`** is for 0..N queries; when no rows match, it returns an empty list, not `null`.
- **`getSingleResult()`** requires one result item: 0 → `NoResultException`, more than 1 → `NonUniqueResultException`.
- **`getSingleResultOrNull()`** (on supported Jakarta Persistence versions) expresses 0..1 as a nullable result while still rejecting multiple results.
- **`Optional<T>`** is a clear contract for 0..1; Hibernate native offers `uniqueResultOptional()`, and Spring Data supports `Optional` return types.
- **A first row is not a unique row.** `setMaxResults(1)` can pick first/latest, but it does not prove uniqueness.
- **Finding the latest record requires a stable `ORDER BY`** with a tie-breaker; never rely on default database order.
- **`NonUniqueResultException`** can stem from missing `WHERE` scopes, missing DB constraints, duplicate data, or row-multiplying joins; diagnose properly.
- **Database unique constraints** protect uniqueness under concurrent writes; unique queries only verify on read.
- **To-many JOINs can multiply SQL rows**; one logical entity can appear multiple times. Hibernate version and query projection govern duplicate-root handling.
- **`COUNT` without `GROUP BY`** normally returns one `Long` value, including 0; `SUM`/`AVG`/`MIN`/`MAX` on an empty set usually return `null`.
- **`GROUP BY`** produces one result item per group, which may be 0 or many; do not default to `getSingleResult()`.
- **`list.size()` on a page is not the total record count.** Use a corresponding count query or `Page.getTotalElements()`.
- **`Slice`** fits when only `hasNext` is needed and a total is unnecessary; it can avoid expensive count queries.
- **`COUNT` across a collection join** can be multiplied; consider `COUNT(DISTINCT root.id)` or `EXISTS`.
- **JPA exceptions and Spring rollback** operate at two different semantic layers; do not catch every `PersistenceException` as "not found".
- **DTO projections and fetch plans** help avoid N+1, out-of-transaction lazy loading, and loading excess associations.
- **Test boundaries of 0/1/2/N** and concurrency to ensure queries return the result shape promised by the API.

**Conclusion:** How results are retrieved in Hibernate must reflect the exact **cardinality semantics** of the use case. If exactly one result is required, use `getSingleResult()` and handle missing/duplicate cases explicitly; if 0..1 is valid, use nullable/`Optional` while still catching duplicate data; if multiple are allowed, use lists/pagination; if only the latest is needed, define ordering and then limit. For aggregate and paginated queries, distinguishing result items, logical entities, SQL rows, and total counts prevents subtle bugs that directly impact application correctness and scalability.
