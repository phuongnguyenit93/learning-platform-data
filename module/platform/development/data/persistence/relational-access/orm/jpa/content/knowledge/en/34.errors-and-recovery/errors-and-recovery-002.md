# Handling NoResultException and NonUniqueResultException by Query Contract in JPA

An application using the Java Persistence API (JPA) frequently needs to query **a single object**: finding an account by email, reading an order by business code, checking a unique tenant configuration, or retrieving the active record for a point in time. The problem is not whether the JPQL runs, but rather: **if the query returns zero results, one result, or multiple results, what should the application do?**

JPA provides `Query.getSingleResult()` and `TypedQuery.getSingleResult()` to execute queries expected to return exactly one result. The two directly related exceptions are:

- **`NoResultException`**: the query returns no results.
- **`NonUniqueResultException`**: the query returns more than one result when a single result is required.

These two states **differ in business meaning**. Not finding a shopping cart that has not been created yet may be normal; not finding a mandatory order may be a `404` or a domain error. Conversely, finding two records when the system guarantees only one is usually a sign of a wrong query, data violating uniqueness, or a schema change—**not** an invitation to arbitrarily pick the first record.

This article explains how to handle both exceptions according to the **query contract**: before writing `catch`, determine what 0/1/many results mean, whether a database uniqueness constraint is needed, and whether after the error the transaction may continue or must roll back under application policy.

The content uses Jakarta Persistence (`jakarta.persistence.*`), with Java, JPQL, Criteria, SQL, and Spring Data JPA examples. For codebases on JPA 2.x (`javax.persistence.*`) or older Spring/Hibernate versions, use the corresponding packages and APIs.

---

## 1. What Is a Query Contract?

A **query contract** is the agreement between a service/repository and its caller regarding:

1. **Search scope**: which entity, which tenant, which status, which point in time.
2. **Valid result cardinality**: `0..1`, `1`, `0..n`, or `1..n`.
3. **Result type**: managed entity, scalar, DTO, `Tuple`, aggregate, or collection.
4. **Meaning of absent data**: normal, business error, or unsynchronized data.
5. **Meaning of multiple results**: normal, valid multiplicity, or invariant violation.
6. **Responsibility on failure**: return Optional, throw a domain exception, roll back, log/emit metrics, or trigger a data-remediation process.
7. **Consistency**: whether reads may come from a replica/cache, transaction isolation, and which writers can modify data.

Example requirement:

> Within each tenant, at most one active `Customer` exists with a given `normalizedEmail`. If no Customer exists, the caller receives `Optional.empty()`. If two matching Customers exist, that is a data error to detect rather than arbitrarily picking one record.

This is a **`0..1`** contract. The same query could be used by a different command with an **`exactly 1`** contract when the customer must exist.

### 1.1. JPQL Alone Does Not Define the Business Contract

```java
SELECT c
FROM Customer c
WHERE c.tenantId = :tenantId
  AND c.normalizedEmail = :email
```

The JPQL statement specifies the search condition; it does not express whether `0` is success or failure, nor does it guarantee uniqueness if the database lacks a corresponding constraint.

### 1.2. Do Not Catch Exceptions Before Defining Expectations

Wrong mindset:

```java
try {
    return query.getSingleResult();
} catch (RuntimeException ex) {
    return null;
}
```

Every SQL error, timeout, mapping bug, or connection failure gets turned into "not found." The caller cannot tell whether the database is broken or whether no Customer exists.

Right mindset: define the query contract, handle only **states permitted by the contract**, and let other errors follow their dedicated error policy.

---

## 2. Zero, One, and Multiple Records

With `getSingleResult()`:

| Number of query results | Primary behavior | Decision to make |
|---|---|---|
| 0 | Throws `NoResultException` | Is absence normal or an error? |
| 1 | Returns that result | Validate value, permissions, and business state |
| 2 or more | Throws `NonUniqueResultException` | Wrong query or violated uniqueness? |

This is the **number of query results as seen by JPA**, which does not necessarily match the number of physical rows processed by the database before the provider maps entities, joins, or projections.

### 2.1. `NoResultException`

```java
Customer c = em.createQuery(
        "SELECT c FROM Customer c WHERE c.id = :id",
        Customer.class
    )
    .setParameter("id", 999L)
    .getSingleResult();
```

If there is no result, JPA throws `jakarta.persistence.NoResultException`.

### 2.2. `NonUniqueResultException`

```java
Customer c = em.createQuery(
        """
        SELECT c FROM Customer c
        WHERE c.city = :city
        """,
        Customer.class
    )
    .setParameter("city", "Da Nang")
    .getSingleResult();
```

If multiple Customers live in the same city, that is a valid data situation but **invalid for an API requiring a single result**. Usually `getResultList()` is needed rather than "fixing" it with `catch`.

### 2.3. Not Every Single-Entity Lookup Needs to Catch Both

If querying by primary key, consider `EntityManager.find()`, which has a different contract: it returns the entity or `null` if absent, and a primary key prevents multiple rows with the same identity in a valid relational model.

---

## 3. Sample Entity for Examples

Using a multi-tenant domain. A Customer can be looked up by ID or by business key `normalizedEmail` within a tenant.

```java
package com.example.customer.domain;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(
    name = "customer",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_tenant_email",
        columnNames = {
            "tenant_id",
            "normalized_email"
        }
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "normalized_email", nullable = false)
    private String normalizedEmail;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private long version;

    protected Customer() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getNormalizedEmail() {
        return normalizedEmail;
    }
    public String getDisplayName() { return displayName; }
}
```

Illustrative SQL:

```sql
CREATE TABLE customer (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    normalized_email VARCHAR(320) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uk_customer_tenant_email
        UNIQUE (tenant_id, normalized_email)
);
```

SQL identity/type syntax varies by database. Depending on soft-delete models or requirements allowing inactive records' emails to be re-registered, the uniqueness policy may differ; later sections analyze this.

### 3.1. Why Use `normalizedEmail`?

If emails are compared as raw input, the application might treat `" USER@example.com "` and `"user@example.com"` as two distinct values. Normalization rules must be defined consistently at the service/domain layer; some systems also depend on case-folding rules and database collation.

### 3.2. Why Is the Tenant Predicate Needed?

Business key queries must preserve proper data scope. The same email may appear across different tenants. Omitting `tenantId` can both trigger `NonUniqueResultException` and create a cross-tenant data leak risk.

---

## 4. `0..1` Contract: Not Found Is Normal

A use case like "find Customer by email; if none exists, allow onboarding" has valid outcomes of **none or exactly one**.

The repository/service should express this with `Optional<Customer>`:

```java
public Optional<Customer> findByEmail(
        EntityManager em,
        long tenantId,
        String normalizedEmail) {

    TypedQuery<Customer> query = em.createQuery(
        """
        SELECT c FROM Customer c
        WHERE c.tenantId = :tenantId
          AND c.normalizedEmail = :email
        """,
        Customer.class
    );

    query.setParameter("tenantId", tenantId);
    query.setParameter("email", normalizedEmail);

    try {
        return Optional.of(
            query.getSingleResult()
        );
    } catch (NoResultException ex) {
        return Optional.empty();
    }
}
```

Crucially, **do not catch `NonUniqueResultException` to return empty**. Under a `0..1` contract, multiple results are abnormal.

### 4.1. Not Found Is Not a Database Error

`Optional.empty()` means "no matching Customer" for the current query; it does not mean the connection is broken, the query timed out, or a permission error occurred.

### 4.2. Optional Expresses Expectations Better Than Null

`Optional<Customer>` forces callers to acknowledge possible absence, reducing the risk of `NullPointerException` from forgotten checks. In some other APIs, returning `null` may also be an accepted contract, provided it is consistent.

### 4.3. Do Not Return `Optional.empty()` on Duplicates

If data has two rows with the same `(tenantId, normalizedEmail)`, `getSingleResult()` throws `NonUniqueResultException`. Allow this exception to be detected or translated into a clear error instead of turning it into "not yet registered."

---

## 5. `exactly 1` Contract: Not Found Is a Business Error

In a command to "update a Customer by mandatory code," not finding one is an error.

```java
public Customer requireCustomer(
        EntityManager em,
        long tenantId,
        String normalizedEmail) {

    TypedQuery<Customer> query = em.createQuery(
        """
        SELECT c FROM Customer c
        WHERE c.tenantId = :tenantId
          AND c.normalizedEmail = :email
        """,
        Customer.class
    );

    query.setParameter("tenantId", tenantId);
    query.setParameter("email", normalizedEmail);

    try {
        return query.getSingleResult();
    } catch (NoResultException ex) {
        throw new CustomerNotFoundException(
            tenantId,
            normalizedEmail,
            ex
        );
    }
}
```

`CustomerNotFoundException` is an application-defined domain exception:

```java
public class CustomerNotFoundException
        extends RuntimeException {

    public CustomerNotFoundException(
            long tenantId,
            String email,
            Throwable cause) {
        super(
            "Customer not found for tenant " + tenantId,
            cause
        );
    }
}
```

Public-facing messages should not include email/PII if log policies or API responses forbid it. The illustrative example retains `cause` for diagnostics.

### 5.1. Domain Exceptions Carry Different Semantics Than JPA Exceptions

`NoResultException` reports what happened when executing `getSingleResult()`. `CustomerNotFoundException` reports what that event means for a specific use case.

### 5.2. Do Not Catch NonUnique Here as "Not Found"

For `exactly 1`, both `0` and `>1` violate expectations, yet **they are not the same error**. `0` can map to not found; `>1` is usually data integrity / ambiguous selection and requires its own handling flow.

### 5.3. Do Not Mask Other Persistence Errors

If the database is unavailable, JPQL syntax is wrong, or the transaction is rollback-only, let the error follow the persistence/infrastructure error path.

---

## 6. `0..n` or `1..n` Contract: Use getResultList

When matching multiple customers is normal, such as searching by city:

```java
List<Customer> customers = em.createQuery(
        """
        SELECT c FROM Customer c
        WHERE c.city = :city
        ORDER BY c.id
        """,
        Customer.class
    )
    .setParameter("city", "Ha Noi")
    .getResultList();
```

`getResultList()` returns a list of results; when there are no results, it returns an **empty list** rather than throwing `NoResultException` for normal absence.

### 6.1. Do Not Use getSingleResult Just to Grab One List Item

If a query can legitimately return multiple records, `NonUniqueResultException` indicates **the wrong API was chosen**.

### 6.2. `1..n` Contract

If at least one result must exist:

```java
List<Customer> matches = query.getResultList();

if (matches.isEmpty()) {
    throw new CustomerNotFoundException(
        tenantId, email, null
    );
}
```

When multiple results are valid, there is no need to catch `NonUniqueResultException`.

### 6.3. Returning an Empty List Does Not Eliminate Infrastructure Errors

DB connection exceptions, timeouts, or mapping failures can still happen while fetching a list; do not replace proper handling with `catch (RuntimeException) return List.of()`.

---

## 7. API Selection Table by Valid Cardinality

| Contract | 0 results | 1 result | 2+ results | Recommended API |
|---|---|---|---|---|
| `0..1` | Normal | Normal | Error | `Optional<T>` via `getSingleResult` or `getSingleResultOrNull` when supported |
| `exactly 1` | Domain error | Normal | Uniqueness error | `getSingleResult` |
| `0..n` | Empty list | Single-element list | List | `getResultList` |
| `1..n` | Domain error | List | List | `getResultList` + empty check |
| "Get latest record" | Can be empty | One record | Multiple ordered records | `ORDER BY` + `setMaxResults(1)` per contract |
| "Check existence" | false | true | true | COUNT/EXISTS or bounded query depending on purpose |
| Lookup by primary key | null | Entity | DB PK prevents duplicates | `EntityManager.find` |

**Do not use `setMaxResults(1)` in place of a unique query if the contract requires `0..1`.** It turns duplicate detection into picking an arbitrary record.

---

## 8. `getSingleResult()` and `getSingleResultOrNull()`

Jakarta Persistence API has different versions. Environments supporting **Jakarta Persistence 3.2** add `getSingleResultOrNull()` on queries.

### 8.1. getSingleResult

```java
Customer result = query.getSingleResult();
```

- `0` results: `NoResultException`.
- `1` result: returns result.
- `2+` results: `NonUniqueResultException`.

### 8.2. getSingleResultOrNull (Check Version)

On Jakarta Persistence **3.2 and above**, you can write:

```java
Customer result = query.getSingleResultOrNull();

return Optional.ofNullable(result);
```

- `0` results: returns `null`.
- `1` result: returns result.
- `2+` results: can still throw `NonUniqueResultException`.

**Do not copy this method into Jakarta Persistence 3.0/3.1 or JPA 2.x projects if the API dependency does not have it.** Check your `jakarta.persistence-api` version and implementation. Do not add the method by casting to a provider-specific interface and claiming the code is portable.

### 8.3. Do Not Use getSingleResultOrNull to Swallow Duplicates

This method only changes how **absence of results** is expressed; it does not remove the at-most-one-result rule.

### 8.4. Difference from `find`

`em.find(Customer.class, id)` returns `null` if the entity for that PK does not exist. There is no need to catch/convert `NoResultException` for `find`, because that is not `find`'s contract.

---

## 9. Using getResultList with a Limit of Two Results to Express `0..1`

Some codebases want to avoid relying on `getSingleResult()` exceptions for normal absence:

```java
public Optional<Customer> findOptional(
        EntityManager em,
        long tenantId,
        String email) {

    List<Customer> matches = em.createQuery(
            """
            SELECT c FROM Customer c
            WHERE c.tenantId = :tenantId
              AND c.normalizedEmail = :email
            """,
            Customer.class
        )
        .setParameter("tenantId", tenantId)
        .setParameter("email", email)
        .setMaxResults(2)
        .getResultList();

    if (matches.isEmpty()) {
        return Optional.empty();
    }

    if (matches.size() > 1) {
        throw new DuplicateCustomerIdentityException(
            tenantId
        );
    }

    return Optional.of(matches.get(0));
}
```

`DuplicateCustomerIdentityException` is a dedicated domain exception.

### 9.1. Why Limit to 2 Instead of 1?

To distinguish the three states `0`, `1`, and `2+`, fetching at most **two** results is enough for a simple entity query.

### 9.2. A Limit of Two Is Only a Cardinality Check Method

It does not replace a database UNIQUE constraint, does not replace transaction isolation, and does not guarantee detecting all duplicates if the query uses collection fetch joins, in-memory pagination, or projections that complicate cardinality.

### 9.3. Avoid Collection Fetch Joins in Uniqueness Checks

If the goal is to check a single Customer by business key, query the simple root entity with the proper predicate. Fetch children in a separate query/fetch plan after identifying the Customer if needed.

### 9.4. The Operation Is Not Atomic Against Concurrent Writers

A `setMaxResults(2)` query only observes results at the moment dictated by query/transaction semantics. Another transaction can still INSERT a duplicate between read and write if no unique constraint or appropriate locking/isolation exists.

### 9.5. When Should You Choose This Approach?

It can make sense if the team prefers `List` + explicit branching, wants to observe `0/1/>1`, or needs code to run on a JPA version lacking `getSingleResultOrNull()`. If the provider handles `getSingleResult()` reliably and not-found is a valid domain exception, there is no need to rewrite every query.

---

## 10. `setMaxResults(1)` Does Not Prove Uniqueness

Anti-pattern:

```java
Customer customer = em.createQuery(
        """
        SELECT c FROM Customer c
        WHERE c.normalizedEmail = :email
        """,
        Customer.class
    )
    .setParameter("email", email)
    .setMaxResults(1)
    .getSingleResult();
```

If multiple Customers share the same email, the query can still return one result due to LIMIT/row restriction. The caller mistakenly believes the "single unique Customer" contract holds.

### 10.1. When `setMaxResults(1)` Is Right

If the requirement is "get the **latest event** by timestamp, allowing multiple events":

```java
List<LoginEvent> latest = em.createQuery(
        """
        SELECT e FROM LoginEvent e
        WHERE e.userId = :userId
        ORDER BY e.createdAt DESC, e.id DESC
        """,
        LoginEvent.class
    )
    .setParameter("userId", userId)
    .setMaxResults(1)
    .getResultList();
```

This is a **select-one-by-order** contract, not a uniqueness verification.

### 10.2. Always Include ORDER BY When Fetching "First" by Business Logic

Without explicit ordering, the database can return different rows after query plan or index changes. Add a stable tie-breaker such as `id DESC`.

### 10.3. "First" Does Not Mean Unique Data

`findFirstBy...` in a repository also picks according to a policy and does not replace a unique constraint.

---

## 11. Special Behavior of Aggregate Queries

Not all queries matching zero entity rows throw `NoResultException`.

### 11.1. COUNT Returns One Aggregate Result

```java
Long count = em.createQuery(
        """
        SELECT COUNT(c)
        FROM Customer c
        WHERE c.tenantId = :tenantId
          AND c.normalizedEmail = :email
        """,
        Long.class
    )
    .setParameter("tenantId", tenantId)
    .setParameter("email", email)
    .getSingleResult();
```

Even when no Customer matches, `COUNT` without `GROUP BY` normally returns **one scalar result of 0**, so `NoResultException` is not thrown.

### 11.2. SUM/AVG/MIN/MAX Over an Empty Set

```java
BigDecimal total = em.createQuery(
        """
        SELECT SUM(p.amount)
        FROM Payment p
        WHERE p.orderId = :orderId
        """,
        BigDecimal.class
    )
    .setParameter("orderId", orderId)
    .getSingleResult();
```

Over an empty set, aggregates other than COUNT can return **one result with value `null`**, without necessarily throwing `NoResultException`.

Therefore, distinguish:
- No **result row**.
- One **result row with a null scalar value**.

### 11.3. GROUP BY Changes Result Count

```java
SELECT c.status, COUNT(c)
FROM Customer c
GROUP BY c.status
```

This can return multiple groups or zero groups. Calling `getSingleResult()` can produce `NonUniqueResultException` when multiple groups exist, and no groups can lead to NoResult. Use `getResultList()` for grouped aggregate reports.

### 11.4. HAVING and Query Predicates

An aggregate with `GROUP BY`/`HAVING` can filter out groups. Do not mechanically apply the assumption "every aggregate returns exactly one result."

### 11.5. Scalar NULL and Optional

`Optional.of(query.getSingleResult())` throws `NullPointerException` if the scalar result is null. If a scalar query can return null, use `Optional.ofNullable(...)` and decide whether you need to distinguish a null aggregate from no result at all.

---

## 12. `NoResultException` Differs from `null` Inside a Result

Consider:

```java
String alias = em.createQuery(
        """
        SELECT c.nickname
        FROM Customer c
        WHERE c.id = :id
        """,
        String.class
    )
    .setParameter("id", id)
    .getSingleResult();
```

Two scenarios are possible:

1. No Customer with that ID: the query has **0 results**, `getSingleResult()` throws `NoResultException`.
2. Customer exists but `nickname` is SQL NULL: the query has **1 result** with value `null`, `getSingleResult()` may return null.

These two cases have different meanings. If business logic needs to distinguish "Customer does not exist" from "Customer has a null nickname," query the entity or a projection with a distinguishing marker instead of returning only a nullable scalar.

### 12.1. `getSingleResultOrNull` Can Make These Two States Look Identical

A method that returns null for no result can also return null when a scalar result is null. If callers must distinguish them, use a different query/result model.

### 12.2. Avoid Catching NoResult and Treating It as a Null Field

An entity not existing is different from a property of an existing entity being empty. The data contract must reflect that distinction.

---

## 13. JOIN Complicates Cardinality

A query:

```java
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.orderNumber = :number
```

can produce multiple SQL joined rows if the Order has multiple Lines, even though it is the same Order root.

### 13.1. Result Cardinality Is What the JPA Query API Sees

`getSingleResult()` checks the cardinality of **query results** after the provider handles mapping/projection. Do not infer solely from the SQL row count whether the provider returns one or multiple entity results.

### 13.2. DISTINCT When One Root Entity Is Needed

```java
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.orderNumber = :number
```

`DISTINCT` can eliminate duplicate entity results caused by joins. However, it **does not fix** data where two different Orders share the same `orderNumber`.

### 13.3. Collection Fetch Joins and Provider Behavior

With `JOIN FETCH o.lines`, Hibernate and other providers/versions may deduplicate entity roots differently, especially with pagination. Do not use `setMaxResults(2)` on a complex to-many fetch join as definitive proof of uniqueness.

### 13.4. Projections Can Produce Multiple Results Even When Root Is Unique

```java
SELECT l.productId
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.orderNumber = :number
```

If an Order has five lines, this yields **five scalar results**. `getSingleResult()` is the wrong choice, even if the database has `UNIQUE(order_number)`.

### 13.5. Query by ID First, Fetch Graph Later

If you need Order uniqueness by business key, look up the simple Order root. Once you have the root, load associations according to the use case's dedicated fetch plan.

---

## 14. DISTINCT Does Not Replace a UNIQUE Constraint

`SELECT DISTINCT c` removes duplicate **query results** per SQL/JPA semantics. It does not prevent two distinct entity rows from having the same email.

Example data:

```text
id  tenant_id  normalized_email
1   10         a@example.com
2   10         a@example.com
```

Query:

```java
SELECT DISTINCT c
FROM Customer c
WHERE c.tenantId = 10
  AND c.normalizedEmail = 'a@example.com'
```

still yields **two Customers with different identities**. This violates business uniqueness if the contract demands at most one.

### 14.1. GROUP BY Is Not a Way to Hide Duplicates

Grouping by email and taking an arbitrary `MAX(id)` can lose data/hide bugs. Only use aggregation if the business **truly** wants an aggregate or has a defined record-selection rule.

### 14.2. DISTINCT Can Impact Performance

`DISTINCT` on a query with large joins can add sorting/hashing and alter the SQL execution plan. Understand the cause of duplicates before adding DISTINCT.

---

## 15. `EntityManager.find()` Has a Different Contract

Primary key lookup:

```java
Customer customer =
    em.find(Customer.class, customerId);

if (customer == null) {
    throw new CustomerNotFoundException(
        tenantId, null, null
    );
}
```

`find` has entity-or-null semantics for a primary key. Do not expect `NoResultException` from `find` just because no row exists.

### 15.1. Primary Key Represents Identity Uniqueness

The database must protect the primary key, so duplicate PK errors in principle occur on write/migration, not as a `find` query returning multiple rows.

### 15.2. Tenant Authorization Is Still Required

`find(Customer.class, id)` does not automatically apply a tenant condition on a normal business column. If the ID comes from the client, verify ownership or use a scoped query:

```java
SELECT c FROM Customer c
WHERE c.id = :id
  AND c.tenantId = :tenantId
```

Do not leak whether an ID belonging to another tenant exists.

### 15.3. `getReference()` Is Not Equivalent to `find()`

`em.getReference()` can return a lazy reference and detect a missing entity when state is accessed per provider semantics, typically via `EntityNotFoundException`. Do not use it as a portable API to immediately verify existence.

---

## 16. Criteria API Has the Same Cardinality Contract

Criteria Query only changes how the query is constructed, not the semantics of `getSingleResult`.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> root = cq.from(Customer.class);

cq.select(root)
  .where(
      cb.and(
          cb.equal(root.get("tenantId"), tenantId),
          cb.equal(root.get("normalizedEmail"), email)
      )
  );

TypedQuery<Customer> query = em.createQuery(cq);

Customer customer = query.getSingleResult();
```

Depending on results:
- 0 → `NoResultException`.
- 1 → Customer.
- multiple → `NonUniqueResultException`.

### 16.1. Static Metamodel

If a generated `Customer_` exists:

```java
cb.equal(root.get(Customer_.tenantId), tenantId)
```

it can help reduce field-name typos. However, the static metamodel does not protect data uniqueness by itself.

### 16.2. Criteria JOINs Can Also Multiply Results

A Criteria query joining a to-many association still requires checking result cardinality, DISTINCT, and query purpose just like JPQL.

---

## 17. NamedQuery and Native Query

`@NamedQuery` is a way to name a query at mapping/configuration time:

```java
@NamedQuery(
    name = "Customer.byTenantEmail",
    query = """
        SELECT c FROM Customer c
        WHERE c.tenantId = :tenantId
          AND c.normalizedEmail = :email
        """
)
@Entity
public class Customer {
    // ...
}
```

Invocation:

```java
Customer c = em.createNamedQuery(
        "Customer.byTenantEmail",
        Customer.class
    )
    .setParameter("tenantId", tenantId)
    .setParameter("email", email)
    .getSingleResult();
```

The exception semantics of `getSingleResult()` do not change just because the query is named.

### 17.1. Native Query

```java
Object result = em.createNativeQuery(
        """
        SELECT normalized_email
        FROM customer
        WHERE tenant_id = ?1
          AND id = ?2
        """
    )
    .setParameter(1, tenantId)
    .setParameter(2, customerId)
    .getSingleResult();
```

Native queries still have the corresponding JPA Query API cardinality semantics. However, scalar JDBC/JPA result types, mappings, and database dialects can differ from typed JPQL queries.

### 17.2. Do Not Assume Query Names Enforce Uniqueness

A named query called `findUniqueCustomer` does not create a unique constraint. The contract must be backed by data/schema and tests.

---

## 18. When Is `NonUniqueResultException` a Serious Error?

Suppose a repository promises:

```java
Optional<Customer> findByTenantAndEmail(
    long tenantId,
    String email
);
```

If the database actually allows multiple Customers with the same key, there are two possibilities:

1. **Wrong query contract**: email is not unique as the business assumed; should return a List or define a rule to pick one.
2. **Broken data invariant**: it was supposed to be unique, yet the schema/migrations/writers produced duplicates.

Both require **diagnosis**, not immediately switching to `setMaxResults(1)`.

### 18.1. Duplicate Data and Business Impact

If two Customer records share the same email in a tenant, the system could:
- Send information to the wrong person.
- Record payments under the wrong account.
- Attach orders to an arbitrary Customer.
- Cause an authorization leak.
- Create unstable identity mapping.

### 18.2. Distinguish Duplicates Caused by Query Joins

Before concluding the data itself is duplicated, check whether the query has a to-many JOIN or projection. The root data may be unique while the query shape produces multiple results.

### 18.3. NonUnique Is Not an "Optional" Outcome

An optional single lookup promises at most one. When two exist, that promise has been broken; returning optional empty does not solve it.

---

## 19. Unique Constraints Are a Necessary Layer of Defense

Annotation:

```java
@Table(
    name = "customer",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_tenant_email",
        columnNames = {
            "tenant_id",
            "normalized_email"
        }
    )
)
```

This can assist DDL generation, but in production you should manage schemas through migrations and verify the constraint actually exists.

SQL:

```sql
ALTER TABLE customer
ADD CONSTRAINT uk_customer_tenant_email
UNIQUE (tenant_id, normalized_email);
```

### 19.1. Why Not Just SELECT Before INSERT?

Two transactions running concurrently:

```text
Transaction A                 Transaction B
---------------------------   ---------------------------
SELECT -> 0 rows              SELECT -> 0 rows
INSERT same email             INSERT same email
COMMIT                        COMMIT
```

Without a database constraint/concurrency control, both can create duplicates. A precheck only improves early user feedback; it does not replace DB uniqueness.

### 19.2. Conflicts May Surface at Flush/Commit

Unique violations typically arise when INSERT/UPDATE is sent to the DB or when constraints are checked. They may be translated by the provider/Spring into `PersistenceException`/`DataIntegrityViolationException`, **not** `NonUniqueResultException`, since it is not a single-result read error.

### 19.3. Not All Constraints Are Portable Across Databases

Unique NULL handling, case-insensitive collations, functional indexes, partial indexes, and deferrable constraints vary by vendor. Always test on the target DB.

### 19.4. Do Not Write `@Table` Constraints and Assume Migrations Ran

Annotations are mapping metadata. If automatic schema generation is off or a migration tool is used, ensure the corresponding DDL has been applied to the real database.

---

## 20. Soft Delete Complicates Uniqueness

A rule might state:

> Within each tenant, at most one **active** Customer may use a given normalizedEmail; soft-deleted records may be kept for history.

If a query filters only by email without `deleted=false`, old + new records can return multiple rows:

```java
SELECT c FROM Customer c
WHERE c.tenantId = :tenantId
  AND c.normalizedEmail = :email
  AND c.deleted = false
```

### 20.1. The Business Contract Must Define Active

A login lookup typically needs only the active Customer. An audit lookup may need deleted records too and should use a List rather than single result.

### 20.2. Unique Constraints Must Align with the Rule

A unique constraint on `(tenant_id, normalized_email)` blocks duplicates even when soft-deleted. If policy allows reuse, a different schema design is needed (such as a filtered/partial unique index where supported by the DB, or a separate identity table), not merely adding `deleted=false` to JPQL.

### 20.3. Do Not Blindly Rely on Provider Filters

Hibernate filters/soft-delete mappings are version-dependent features/configurations and can affect all queries. The query contract must be explicit about whether deleted rows are excluded automatically.

---

## 21. Case-Insensitive Email Uniqueness Must Be Consistent

Suppose two rows exist:

```text
User@Example.com
user@example.com
```

Databases/collations can handle comparison and unique constraints differently.

Strategies include:
- Storing `normalizedEmail` per an agreed-upon rule.
- Using a unique index on an expression/collation if supported by the DB.
- Enforcing the same rule in both the application service and database.
- Managing migrations when changing normalization policies.

### 21.1. Do Not Write `LOWER()` and Assume Uniqueness Is Guaranteed

```java
WHERE LOWER(c.email) = LOWER(:email)
```

can cause a query to return two legacy Customers whose emails differ in case. Without a corresponding unique constraint, `NonUniqueResultException` can still occur.

### 21.2. Unicode and Locale

Email and username normalization have many technical edge cases (case folding, Unicode, local-part rules). Do not apply a generic rule unapproved by the business and treat it as universal identity for every system.

---

## 22. Transaction Semantics of the Two JPA Exceptions

An important point in the JPA specification: **`NoResultException` and `NonUniqueResultException` do not automatically cause the current transaction to be marked rollback-only solely because JPA threw the exception**.

This means JPA does not treat these two cardinality outcomes as transaction-level errors that must abort all prior work.

### 22.1. Do Not Assume Every JPA RuntimeException Rolls Back Identically

Some other persistence failures can mark the transaction rollback-only; NoResult/NonUnique have special rules in the JPA API.

### 22.2. The Application Can Still Decide to Roll Back

A command that already modified inventory and then discovers a mandatory Customer is missing must roll back the entire command, even though JPA `NoResultException` itself does not mandate rollback. The decision belongs to the **business contract / transaction owner**.

### 22.3. Distinguish JPA Exceptions from Spring Rules

Spring `@Transactional` normally rolls back on unchecked exceptions if the exception **escapes the transactional method/proxy** under default rollback rules. That includes a domain exception or an unhandled `NoResultException`.

Thus, both statements can be true simultaneously:

- Under JPA, `NoResultException` alone does not mark the transaction rollback-only.
- Under Spring, when an unchecked exception escapes a `@Transactional` method, the transaction interceptor may mark rollback.

### 22.4. Catching Inside the Service Can Allow the Transaction to Continue

```java
@Transactional
public void optionalLookupAndContinue() {
    try {
        Customer c = singleQuery.getSingleResult();
        // ...
    } catch (NoResultException ex) {
        // "Not found" is a normal state.
    }

    // Can continue if the transaction is still valid
    // and business logic permits.
}
```

However, do not guess transaction state solely from the exception name if an earlier error occurred or the framework/provider marked rollback for another reason.

---

## 23. RESOURCE_LOCAL: Handling Inside a Transaction

Pure JPA example:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Optional<Customer> result;

    try {
        Customer c = em.createQuery(
                """
                SELECT c FROM Customer c
                WHERE c.tenantId = :tenant
                  AND c.normalizedEmail = :email
                """,
                Customer.class
            )
            .setParameter("tenant", tenantId)
            .setParameter("email", normalizedEmail)
            .getSingleResult();

        result = Optional.of(c);
    } catch (NoResultException ex) {
        result = Optional.empty();
    }

    // Continue business processing while transaction is valid.
    tx.commit();

} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }
    throw failure;
} finally {
    em.close();
}
```

The template above only illustrates transaction ownership and catching NoResult under an optional contract. In a real application, `result` should be used/returned per service design, and any prior changes should be evaluated before committing.

### 23.1. When NonUnique Appears

If the contract requires a unique Customer, let NonUnique propagate to the outer catch to roll back the command, or translate it into a domain exception for the transaction owner to handle.

### 23.2. Do Not Call Commit When DB/Transaction Has Already Failed

`NoResultException` has special JPA semantics, yet another SQL/flush error may already have marked the transaction rollback-only. Do not catch all persistence exceptions and try to commit.

---

## 24. Spring @Transactional: Escaping Exceptions and Rollback

Example:

```java
@Service
public class CustomerCommandService {

    private final CustomerRepository repository;

    @Transactional
    public void updateEmail(long customerId, String email) {

        Customer customer =
            repository.requireCustomer(customerId);

        customer.changeEmail(email);
    }
}
```

If `requireCustomer` throws `CustomerNotFoundException extends RuntimeException` and the exception escapes the method, the Spring transaction interceptor typically marks rollback by default.

### 24.1. Read-Only Queries

If a method only looks up data:

```java
@Transactional(readOnly = true)
public Optional<Customer> lookup(...) {
    return repository.findByTenantAndEmail(...);
}
```

`Optional.empty()` is normally a valid result requiring no exception/rollback. However, a read-only transaction does not create uniqueness and does not turn a database read replica into a strongly consistent source.

### 24.2. Catching Outside the Proxy Differs from Catching Inside

```java
try {
    service.updateEmail(...);
} catch (CustomerNotFoundException ex) {
    // The service's transaction may already have rolled back.
}
```

This differs from catching not-found inside the service and continuing in the same transaction. Understand where the transaction interceptor sits.

### 24.3. noRollbackFor Is a Specific Policy

Spring allows configuring rollback rules, but `noRollbackFor` should not be used merely to mask a data integrity failure. Instead, cleanly separate normal `0` cases (`Optional`) from commands that must roll back.

---

## 25. Spring Data JPA and Optional<T>

A repository:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    Optional<Customer>
        findByTenantIdAndNormalizedEmail(
            Long tenantId,
            String normalizedEmail
        );
}
```

Expected declarative semantics:

- No Customer → `Optional.empty()`.
- One Customer → `Optional.of(customer)`.
- Multiple Customers → violates single-result contract, usually represented via a Spring Data/provider exception.

### 25.1. Do Not Rely on a Single Concrete Exception Class Across All Versions

Spring exception translation may convert JPA `NonUniqueResultException` into `IncorrectResultSizeDataAccessException` or other exceptions in the `DataAccessException` hierarchy depending on query path/version. Do not write code catching only one concrete vendor exception across all layers and claim it is portable.

### 25.2. Derived Queries Do Not Create DB UNIQUE

The name `findByTenantIdAndNormalizedEmail` expresses query structure. A database unique constraint remains the guard when concurrent transactions insert/update.

### 25.3. @Query Also Shares the Same Contract

```java
@Query("""
    SELECT c FROM Customer c
    WHERE c.tenantId = :tenantId
      AND c.normalizedEmail = :email
    """)
Optional<Customer> findUnique(
    @Param("tenantId") Long tenantId,
    @Param("email") String normalizedEmail
);
```

An `Optional` return type states the method expects at most one entity; it does not eliminate duplicates.

### 25.4. `findFirstBy`/`findTopBy`

```java
Optional<LoginEvent>
    findFirstByUserIdOrderByCreatedAtDescIdDesc(
        Long userId
    );
```

Appropriate for a "latest event" query, **not** to bypass duplicate data for a business key that should be unique.

---

## 26. Exception Translation Across Layers

A system typically has multiple layers:

```text
Database / JDBC
       |
JPA provider (Hibernate/EclipseLink)
       |
PersistenceException / NoResult / NonUnique
       |
Spring DataAccessException translation (if used)
       |
Repository/service domain contract
       |
HTTP/API error mapping
```

### 26.1. Do Not Expose Raw JPA Exceptions Directly to Clients

A public API should not return stack traces, JPQL queries, table names, or someone else's `normalizedEmail`. Services should convert business-meaningful cases into clear error codes.

### 26.2. Selective Translation Principle

- `NoResultException` in an optional query → `Optional.empty`.
- `NoResultException` in a required query → `CustomerNotFoundException`.
- `NonUniqueResultException` in a unique lookup → data integrity / ambiguous lookup exception.
- SQL timeout/connection/mapping errors → separate infrastructure error policy.
- Unique constraint failure on INSERT → separate conflict policy, not `NonUniqueResultException`.

### 26.3. Preserve Cause for Diagnostics

Domain exceptions can keep the original exception in the cause chain, while client responses use controlled messages/codes.

---

## 27. Mapping HTTP Statuses by Business Semantics

There is no rule that "`NoResultException` always = HTTP 404." HTTP mapping depends on the API contract.

| Scenario | Usually appropriate response | Reason |
|---|---|---|
| `GET /customers/{id}` resource not in scope | 404 | Resource not found |
| `GET /customers?email=...` search endpoint | 200 + empty list, or other contract | Search returning no results can be normal |
| Create flow checking email availability | Absence of Customer is valid | Not an HTTP 500 |
| Request tries to link a mandatory non-existent Customer | 404/422 per API semantics | Invalid input reference |
| Unique lookup returns multiple Customers | 500/incident or internal error code | Data/query violated invariant |
| Client sends duplicate key on create | 409 in many API designs | Conflict with unique constraint |
| Database unavailable | 503/5xx per operations | Cannot be treated as "not found" |
| Cross-tenant ID | 404/403 per security policy | Avoid leaking existence |

### 27.1. Do Not Automatically Map NonUnique to 409

If a client only reads by email and the DB holds erroneous duplicates, this is normally a server/data integrity error. `409` is usually for conflicts caused by a valid request or resource state conflicts, not every internal data error.

### 27.2. Do Not Reveal the Second Record's Identity

If `NonUnique` involves an email/username, the response must not list other people's Customer IDs. Log correlation IDs and redacted context.

---

## 28. Logging and Monitoring the Two Errors

`NoResultException` on an optional lookup can be a normal path. Logging ERROR with a stack trace every time will flood logs and trigger false alerts.

### 28.1. Observability Classification

- Optional no result: metric or DEBUG if needed.
- Required no result: WARN/INFO per business logic; do not treat as a database outage.
- NonUnique on a unique contract: ERROR/alert because data or query needs inspection.
- Infrastructure failure: ERROR per timeout/connection policy.

### 28.2. Useful Log Metadata

Logs can include:
- Query name or use-case identifier.
- Tenant ID if permitted by policy.
- Correlation/request ID.
- Result cardinality category.
- Provider exception class/cause (internal).
- Transaction/operation type.
- Schema migration/version reference.

Avoid logging raw passwords, access tokens, full emails, or unnecessary personal data.

### 28.3. High No-Result Counts Are Not Always Errors

An autocomplete/search endpoint may frequently return empty. Monitor rates in business context; do not alert simply because `NoResultException` occurred when the code already uses an appropriate optional contract.

### 28.4. NonUnique Must Have a Remediation Process

When abnormal duplicates occur, it must be clear which team owns the data, whether a migration will clean up data, and which constraint will be applied after remediation.

---

## 29. Should You Retry on NoResultException?

Normally, **immediately retrying the same query will not make a record appear** unless there is a clear transient cause.

### 29.1. Read-After-Write / Eventual Consistency

If the system reads from a read replica or delayed projection, not found may be temporary. In that case, retries must be grounded in consistency design (read primary, bounded retries, backoff, SLA)—not because `NoResultException` indicates a broken DB.

### 29.2. Retrying Inside a Snapshot Transaction

Under fixed snapshot isolation, repeating the same query in the same transaction may keep seeing the old snapshot. Understand your isolation level before designing retries.

### 29.3. Do Not Retry Infinitely

A genuinely non-existent resource should not keep requests waiting indefinitely. Enforce timeouts and return the proper status.

---

## 30. Should You Retry on NonUniqueResultException?

Normally **no**. If a query returns multiple results due to duplicate data or a wrong query contract, re-running it will very likely produce the same result.

### 30.1. Identify the Cause Before Any Retry

- Did a JOIN create result multiplicity?
- Is the tenant predicate missing?
- Is a soft-delete/active status filter missing?
- Is an effective date/validity interval missing?
- Is historical data allowed to repeat?
- Is a database unique constraint missing?
- Does a query projection return multiple scalar/tuple rows?

### 30.2. Do Not Arbitrarily Pick the Record with the Lowest ID

A clause like:

```java
ORDER BY c.id
setMaxResults(1)
```

can hide serious duplicates. Only use it when the **business contract explicitly defines** a precedence rule, such as effective configuration with priority/validity rules.

### 30.3. Data Repair Does Not Belong in a Catch Block

Do not write code that automatically deletes or merges a Customer inside a NonUnique catch block without a domain migration/approval. Duplicate identities can involve orders, payments, and permissions.

---

## 31. "Latest Active Configuration" Differs from a Unique Config Contract

For example, each tenant has multiple configuration versions and the API needs **the latest currently active one**.

```java
List<TenantConfiguration> configs = em.createQuery(
        """
        SELECT c FROM TenantConfiguration c
        WHERE c.tenantId = :tenantId
          AND c.active = true
        ORDER BY c.effectiveFrom DESC, c.id DESC
        """,
        TenantConfiguration.class
    )
    .setParameter("tenantId", tenantId)
    .setMaxResults(1)
    .getResultList();
```

This is a **select-result-by-precedence-rule** contract, not an assertion that the database holds only one active configuration.

### 31.1. Effective Windows May Require Predicates

If the business rule is strictly one active config at any point in time, the query needs predicates on `effectiveFrom/effectiveTo`, plus appropriate constraints/non-overlap policies.

### 31.2. Do Not Confuse "First" with "Unique"

Selecting the latest record is a different business intent from a unique business key integrity rule.

---

## 32. Two Queries (`COUNT` Then `SELECT`) Are Not Atomic

Anti-pattern:

```java
Long count = countMatchingCustomers(...);

if (count == 1L) {
    return findMatchingCustomer(...);
}
```

Between the two queries, another transaction can INSERT/DELETE/UPDATE depending on isolation level, leading to inconsistent outcomes:

```text
A: COUNT -> 1
B: DELETE matching Customer -> COMMIT
A: SELECT -> 0
```

Or:

```text
A: COUNT -> 1
B: INSERT duplicate -> COMMIT
A: SELECT -> 2
```

### 32.1. Right Direction

A single `getSingleResult()` or `getResultList()` capped at 2 observes cardinality in **one query operation**, while a unique constraint protects the write invariant. If a multi-step decision must be protected, use appropriate transaction isolation, locking, or conditional DML.

### 32.2. Using COUNT Just for Existence Can Be Costly

If business logic only asks "does at least one row exist?", a query designed for existence checking can be more efficient than counting all rows. Just ensure the optimization does not break uniqueness contracts.

---

## 33. Non-Unique Results Caused by Duplicate Data

An internal investigation workflow:

1. Identify the query, parameters, and tenant scope from safe logs/metrics.
2. Check whether JPQL has joins/projections causing multiplicity.
3. Run diagnostic SQL with the same filters on controlled data.
4. Identify the distinct entity IDs sharing the business key.
5. Check migration/constraint state.
6. Identify which writer created the duplicates.
7. Fix write logic and backfill/deduplicate per domain rules.
8. Add a database UNIQUE constraint or appropriate index.
9. Write a regression test for concurrent create/update.
10. Monitor the incident after rollout.

### 33.1. Deduplication May Not Be Simple

Two Customers with the same email may both have orders, addresses, payments, and audit history. Picking "keep lowest ID" can lose data. Domain rules and safe migrations are required.

### 33.2. Unique Indexes Cannot Be Created While Duplicates Remain

First detect and resolve existing duplicates, then apply the constraint in a migration. Do not treat constraint DDL failure as a minor runtime error to ignore.

---

## 34. Multi-Tenant Lookups and Security

Wrong:

```java
SELECT c FROM Customer c
WHERE c.normalizedEmail = :email
```

If the same email exists across multiple tenants, the query can return multiple Customers and throw NonUnique. Even worse: if only one Customer exists in another tenant, the API could return **unauthorized data**.

Properly scoped:

```java
SELECT c FROM Customer c
WHERE c.tenantId = :authenticatedTenantId
  AND c.normalizedEmail = :email
```

### 34.1. Tenant ID Must Come from a Trusted Source

Do not trust a caller-supplied `tenantId` as authorized by default. The service must verify the tenant from the security context or permitted relationship.

### 34.2. Do Not Use "No More NonUnique" as Proof of Security

A missing tenant predicate may return a single result without throwing any exception and still leak data. Cardinality and authorization are two independent requirements.

### 34.3. Not-Found Contract for Cross-Tenant IDs

An API may choose to return 404 rather than 403 to avoid disclosing that another tenant's entity exists. Follow a consistent security policy rather than deciding ad hoc in a repository catch block.

---

## 35. DTO Projections and Tuples Can Differ from Entity Queries

A query:

```java
List<OrderSummary> items = em.createQuery(
    """
    SELECT new com.example.read.OrderSummary(
        o.id, o.orderNumber
    )
    FROM PurchaseOrder o
    JOIN o.lines l
    WHERE o.customer.id = :customerId
    """,
    OrderSummary.class
).setParameter("customerId", customerId)
 .getResultList();
```

can produce multiple DTO results due to joining lines. When you need exactly one `OrderSummary`, specify the business-key/ID predicate and remove join multiplicity.

### 35.1. Constructor Projections Differ from the Entity Identity Map

Two DTOs with the same `o.id` can still be two distinct Java objects if the query returns duplicate rows. Do not mechanically apply provider entity-deduplication assumptions to DTOs.

### 35.2. Tuple Projection

`SELECT o.id, l.productId` returns multiple tuples when an Order has multiple lines; `getSingleResult()` is invalid if the query contract permits multiplicity.

### 35.3. DISTINCT DTO Projections

`DISTINCT` can collapse identical duplicate tuples, but if each tuple contains a different `productId`, multiple results will still remain.

---

## 36. Exception Semantics vs. Other Query Execution Failures

Do not lump everything into NoResult/NonUnique.

| Scenario | Possible exception | Classification direction |
|---|---|---|
| 0 results from single lookup | `NoResultException` | Cardinality per contract |
| 2+ results from single lookup | `NonUniqueResultException` | Cardinality/query/data issue |
| Unbound query parameter | `IllegalArgumentException`/provider exception | Programming/config issue |
| Invalid JPQL | Persistence/provider exception | Code/query issue |
| SQL timeout | QueryTimeout/Persistence exception per semantics | Infrastructure/timeouts |
| Lock timeout | `LockTimeoutException` in locking query | Contention policy |
| DB connection failure | Persistence/JDBC exception | Infrastructure |
| INSERT violates unique | Constraint/Persistence exception | Write conflict |
| Optimistic version conflict | `OptimisticLockException` | Concurrency control |
| Entity deleted while reference used | `EntityNotFoundException` or other per path | Entity lifecycle/reference |

Do not catch `PersistenceException` and return `Optional.empty()` for all scenarios. That causes severe loss of error information.

---

## 37. `getResultStream()` Is Not Free Uniqueness Protection

JPA provides `getResultStream()` in supported versions:

```java
Stream<Customer> stream =
    query.getResultStream();
```

Some providers use true streaming; others fall back to `getResultList().stream()`.

### 37.1. Stream.findFirst() Does Not Protect Uniqueness

```java
Customer c = query.getResultStream()
    .findFirst()
    .orElse(null);
```

This approach can ignore duplicates. If the contract requires at most one, verify cardinality rather than just taking the first item.

### 37.2. Resource Lifecycle

Result streaming can tie up JDBC resources/transactions depending on the provider. Use try-with-resources when needed and do not pass an open stream outside the transaction boundary.

### 37.3. Performance Is Not Better by Default

For queries that need to check at most two rows, `setMaxResults(2).getResultList()` is usually simpler and clearer than relying on provider streaming semantics.

---

## 38. Sample Code Combining Two Contracts in One Repository

```java
public final class CustomerLookupRepository {

    private final EntityManager em;

    public CustomerLookupRepository(EntityManager em) {
        this.em = em;
    }

    private TypedQuery<Customer> queryByIdentity(
            long tenantId,
            String email) {

        return em.createQuery(
                """
                SELECT c FROM Customer c
                WHERE c.tenantId = :tenantId
                  AND c.normalizedEmail = :email
                """,
                Customer.class
            )
            .setParameter("tenantId", tenantId)
            .setParameter("email", email);
    }

    public Optional<Customer> findOptional(
            long tenantId,
            String email) {

        try {
            return Optional.of(
                queryByIdentity(
                    tenantId, email
                ).getSingleResult()
            );
        } catch (NoResultException ex) {
            return Optional.empty();
        }
    }

    public Customer require(
            long tenantId,
            String email) {

        return findOptional(tenantId, email)
            .orElseThrow(
                () -> new CustomerNotFoundException(
                    tenantId, email, null
                )
            );
    }
}
```

### 38.1. Both Methods Still Detect NonUnique

`findOptional` does not catch NonUnique, because that is a uniqueness violation. `require` inherits that behavior.

### 38.2. Normalize in the Domain Before Querying

In the application service, normalize the email per policy before passing it to the repository. Do not let each query invent a different rule.

### 38.3. DTO/Domain Return Types

For read APIs, entities can be mapped to DTOs after the repository call. Do not expose detached entities directly as an API contract when lazy associations, security, or serialization concerns exist.

---

## 39. Testing: 0, 1, and 2+ Results

At minimum, prepare three fixture sets for every single-result query contract.

### 39.1. Case 0

Do not seed a matching Customer; call lookup:

```java
Optional<Customer> found =
    repository.findOptional(tenantId, email);

assertTrue(found.isEmpty());
```

For `require`:

```java
assertThrows(
    CustomerNotFoundException.class,
    () -> repository.require(tenantId, email)
);
```

### 39.2. Case 1

Seed exactly one Customer with `tenantId`/`email`; assert the returned ID/value matches accurately.

### 39.3. Case 2+

If the database already enforces a unique constraint, **you cannot seed two records violating that constraint** in a normal integration test. Options include:

- Testing an intentionally non-unique query, such as `WHERE city = :city`, with two valid Customers.
- Using a join/projection query that produces multiple results by design.
- Testing legacy duplicate data in a separate pre-migration schema/fixture.
- Using repository-level tests with an appropriate provider, without pretending DB uniqueness was tested if mocked.

Example:

```java
TypedQuery<Customer> query = em.createQuery(
    """
    SELECT c FROM Customer c
    WHERE c.city = :city
    """,
    Customer.class
);

query.setParameter("city", "Da Nang");

assertThrows(
    NonUniqueResultException.class,
    query::getSingleResult
);
```

The precondition is that the fixture actually has multiple Customers in that city; the initial sample class needs a `city` field added for this test.

### 39.4. Testing Constraints Separately

Add an integration test where two concurrent transactions attempt to create the same Customer key and verify the database allows at most one transaction to commit under the constraint/isolation. That tests write-side uniqueness, separate from a NonUnique read test.

---

## 40. Testing Transaction Semantics in Pure JPA and Spring

### 40.1. JPA Test Showing No Automatic Rollback Mark

You can open a transaction, run an optional single query with no result, catch `NoResultException`, then continue with a valid operation and commit. This verifies JPA exception semantics on your active provider.

### 40.2. Spring Test for Exceptions Escaping a Proxy

A `@Transactional` service throwing an unchecked domain exception to its caller normally rolls back under Spring defaults. Integration tests must invoke through the real proxy rather than calling a method within the same bean and assuming the interceptor ran.

### 40.3. Watch Out for @Transactional on Test Methods

The Spring test framework may roll back the test transaction after the test completes. Do not treat disappearing data after a test as proof that the service's `@Transactional` rolled back properly on an exception. Use explicit transaction boundaries, `TransactionTemplate`, or an appropriate test runner to observe committed state.

### 40.4. Do Not Mix the Two Cases

Testing "JPA NoResult does not mark rollback by itself" differs from testing "Spring rolls back when an unchecked exception escapes a transactional boundary." Both expectations should be explicitly documented.

---

## 41. Unit Tests Alone Do Not Prove JPA Cardinality

A mock:

```java
when(query.getSingleResult())
    .thenThrow(new NoResultException());
```

can test exception mapping in a repository adapter, but does not prove:
- JPQL actually returns 0/2 results.
- The query includes the proper tenant predicate.
- How the provider deduplicates entity roots.
- That the DB unique constraint exists.
- That transaction rollback semantics work.
- That aggregate null/COUNT results behave as expected.

### 41.1. Have Both Types of Tests

- Unit tests: domain mapping / error policy.
- Integration tests: JPA/provider/DB result cardinality, SQL constraints, transaction behaviors.

### 41.2. Test on the Target DB

H2 can differ from PostgreSQL, MySQL, SQL Server, or Oracle on unique NULLs, collation, isolation, and SQL execution. Critical constraints must be tested on a database equivalent to production.

---

## 42. Using a Two-Result Probe to Audit Legacy Contracts

When upgrading a legacy repository where data uniqueness is uncertain, you can temporarily use `setMaxResults(2)` with a simple root query and measure:

```java
List<Customer> matches = query
    .setMaxResults(2)
    .getResultList();

switch (matches.size()) {
    case 0 -> {
        // No result for query.
    }
    case 1 -> {
        // One result for query.
    }
    default -> {
        // At least two results: review contract/data.
    }
}
```

The `switch` example uses modern Java syntax; if the project uses an older Java version, use `if/else`.

### 42.1. Do Not Keep "Silent Choose One" After the Audit Phase

If duplicates are detected, decide whether the query should legitimately return a List or whether uniqueness must be fixed via data cleanup + database constraint.

### 42.2. Metrics Must Avoid PII

Count how many single-result lookups have cardinality >1 and record the query identifier and appropriate tenant scope/correlation ID, avoiding emitting raw emails/addresses.

---

## 43. A Structured Recovery Strategy

When an error occurs:

```text
               Query expecting single result
                           |
                           v
                    getSingleResult()
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
      No result        One result     Multiple results
          |                |                |
          v                v                v
    NoResultException    Success   NonUniqueResultException
          |                                 |
          v                                 v
    Query contract?                   Check query shape
      /       \                       + data invariant
   0..1    exactly 1                        |
     |         |                            v
     v         v                    Join duplication?
 Optional    Domain                       /     \
 empty       not-found                 Yes       No
                                       |          |
                                       v          v
                                  Fix query   Clean data /
                                  projection  UNIQUE constraint
```

Recovery principles:

1. Do not turn every error into not-found.
2. Do not turn duplicates into the first result when the contract requires uniqueness.
3. Do not retry infinitely when the data/query has not changed.
4. Do not silently "fix data" inside an ordinary transactional exception handler.
5. Always review transaction ownership and any data modified before the error.

---

## 44. Common Anti-Patterns

| Anti-pattern | Consequence | Right approach |
|---|---|---|
| Catch `RuntimeException`, return null | Hides DB failures and bugs | Catch specifically `NoResultException` per contract |
| Catch NonUnique and return empty | Hides uniqueness violations | Fail/report + investigate |
| `setMaxResults(1)` for unique lookup | Picks an arbitrary record | Unique constraint + single-result API |
| `findFirstBy...` instead of unique key | Fails to detect duplicates | Use Optional unique lookup |
| Count then SELECT as atomic check | Race condition | Single query + DB constraint/locks |
| Omit tenant filter | Cross-tenant duplicates/data leaks | Authenticated tenant scoping |
| Omit deleted/status filter | Lookup returns out-of-scope records | Complete business predicates |
| Add DISTINCT arbitrarily | Masks join duplication, costs SQL work | Fix proper query shape |
| Use getSingleResult on GROUP BY | Multiple groups possible | `getResultList` |
| Assume COUNT=0 throws NoResult | Wrong aggregate semantics | COUNT returns 0 with no-group |
| Assume SUM empty always throws NoResult | Can return null | Handle scalar null |
| Assume `find()` throws NoResult | Wrong API contract | `find()` returns null when absent |
| Assume JPA NoResult always rolls back | Wrong JPA exception semantics | Distinguish JPA vs. Spring rollback |
| Assume Spring won't roll back because JPA doesn't mark | Ignores unchecked exception proxy rule | Test `@Transactional` behavior |
| Catch INSERT unique violation as NonUnique | Confuses read/write failures | Translate DB constraint exception |
| Only `@Table(uniqueConstraints)` with no migration | Production lacks constraint | Schema migration/verification |
| Pick lowest customer ID on email duplicate | Assigns wrong identity/payments | Domain data repair |
| Log every optional miss at ERROR | Alert noise | Log per query contract |
| Expose raw JPQL/PII to HTTP | Security/privacy risk | Redacted API errors |
| Continuously retry duplicate query | Wastes DB, fixes nothing | Investigate data/query |
| Use mocks to prove SQL semantics | Tests the wrong layer | Provider integration test |

---

## 45. Practice Exercises

### Exercise 1: No Customer in Optional Lookup

Repository returns `Optional<Customer>`.

**Answer:** When 0 results, return `Optional.empty()`; do not treat as an infrastructure failure.

### Exercise 2: No Customer in Required Command

A command updates a Customer that must exist.

**Answer:** Translate `NoResultException` into domain not-found, with rollback/HTTP status per command contract.

### Exercise 3: Two Customers Share Email in Same Tenant

Query expects `0..1`.

**Answer:** NonUnique is a contract violation. Do not arbitrarily pick the first result; check constraints, query, and data.

### Exercise 4: Query by City Has Multiple Customers

**Answer:** Use `getResultList()`, not `getSingleResult()`.

### Exercise 5: COUNT Matches Nothing

`SELECT COUNT(c) ...` over an empty set, no GROUP BY.

**Answer:** One scalar result of 0, not NoResult.

### Exercise 6: SUM Matches Nothing

**Answer:** Can return scalar null; distinguish from 0 query results.

### Exercise 7: GROUP BY status

**Answer:** Returns multiple groups; use a List.

### Exercise 8: JOIN OrderLines

An Order has 5 Lines; SELECT Order with join.

**Answer:** Inspect query multiplicity, root DISTINCT/projection, and provider behavior; do not infer from 5 SQL rows that 5 distinct Orders exist.

### Exercise 9: Query DTO Product IDs for an Order

**Answer:** Multiple valid results are possible; use a List.

### Exercise 10: `setMaxResults(1)` Unique Lookup

**Answer:** Hides duplicates; inappropriate.

### Exercise 11: `setMaxResults(2)`

**Answer:** Useful for distinguishing 0/1/2+ in simple root entity queries; does not replace a UNIQUE constraint.

### Exercise 12: `getSingleResultOrNull`

**Answer:** Available in Jakarta Persistence 3.2+; returns null when absent, still must handle NonUnique; absent in older versions.

### Exercise 13: `EntityManager.find`

**Answer:** By primary key returns entity/null; do not catch NoResult for absence.

### Exercise 14: Unique Constraint and Concurrency

Two transactions both query "email doesn't exist" before INSERT.

**Answer:** Prechecks are insufficient. Database UNIQUE must guard conflicting INSERTs.

### Exercise 15: Multi-Tenant Query Missing tenantId

**Answer:** Fix query scope/security; do not just handle exceptions.

### Exercise 16: Soft Delete

One deleted record and one active record share the same email.

**Answer:** The contract must specify active-only vs. history, and the unique index/constraint must align.

### Exercise 17: Case-Insensitive Email

Two values differ in letter case.

**Answer:** Normalization/collation/unique constraints must be consistent; a bare LOWER query does not prevent duplicates.

### Exercise 18: NoResult in JPA Transaction

**Answer:** NoResult alone does not mark rollback-only per JPA spec; business logic/framework may still roll back.

### Exercise 19: Spring Unchecked Exception Escaping @Transactional

**Answer:** Spring rolls back by default under interceptor rules, even though JPA NoResult alone does not require it.

### Exercise 20: Should You Retry NonUnique?

**Answer:** Normally no; diagnose the query/data first.

### Exercise 21: Read Replica Lag Causing NoResult

**Answer:** May need read-primary / bounded retry per consistency contract; do not retry infinitely.

### Exercise 22: Search Endpoint Finds No Match

**Answer:** Usually returns 200 + empty list if the API contract is search; do not automatically map to 404.

### Exercise 23: GET by ID Finds No Match

**Answer:** Usually 404 within authorized scope, per security policy.

### Exercise 24: Database INSERT Unique Violation

**Answer:** This is a write-side constraint failure; not a `getSingleResult` `NonUniqueResultException`.

### Exercise 25: Mocking JPA Query

**Answer:** Unit mocks test exception mapping, not whether the real query returns 0/2 results or whether the DB constraint exists.

### Exercise 26: Spring Data Optional

**Answer:** Optional expresses an expectation of at most one; multiple results can still throw an exception rather than turning into a List or picking an arbitrary entity.

### Exercise 27: DTO Scalar Null

**Answer:** Distinguish one result with null value from no result; use an appropriate query/projection if business logic separates the two states.

### Exercise 28: `findFirstBy...OrderBy...`

**Answer:** Appropriate for retrieving the latest record when multiple records are valid and ordering is explicit; does not prove uniqueness.

---

## 46. Checklist Before Finalizing a Single-Result Query

1. Is the query contract `0..1`, `exactly 1`, `0..n`, or latest/first?
2. Does the caller expect `Optional.empty()` or a domain exception?
3. Did you distinguish no result from a null scalar result?
4. Is `getSingleResult()` used in the right scenario?
5. Was `getSingleResultOrNull()` considered per the exact API version?
6. Is `getResultList()` used if multiple records are valid?
7. Did you avoid `setMaxResults(1)` to hide duplicates?
8. If using `setMaxResults(2)`, is the query simple without unpredictable collection fetch joins/pagination?
9. Did you check whether JOINs/DTO projections produce multiple results?
10. Is DISTINCT used only when semantically appropriate?
11. Is there a tenant predicate from an authenticated context?
12. Are active/deleted/effective-date filters included?
13. Does a real unique constraint/index exist in the production schema?
14. Are normalization/collation consistent with the unique constraint?
15. Is the race between SELECT and INSERT accounted for?
16. Are duplicate reads distinguished from write-time unique violations?
17. Is NoResult a normal business state?
18. Is NonUnique detected/reported instead of swallowed?
19. Did you avoid catching all `PersistenceException` instances as not-found?
20. Are JPA rollback semantics distinguished from Spring `@Transactional` rules?
21. If a command already modified data, is there an appropriate rollback policy when lookup fails?
22. Are external writers/migrations that might introduce duplicates handled?
23. Is telemetry/correlation ID logged without logging PII?
24. Does API status mapping fit the search/resource/command contract?
25. Are there unit tests for error mapping?
26. Are there integration tests for 0, 1, and multiple results?
27. Are there tests for DB unique constraints and concurrent writes?
28. Are aggregate COUNT/SUM/GROUP BY tests present if used?
29. Are queries tested against the target DB/dialect?
30. Is there a remediation plan for legacy duplicate data?

---

## 47. Handling Decision Diagram

```text
                 Service/repository query
                             |
                             v
                    Cardinality contract?
            +----------------+------------------+
            |                |                  |
            v                v                  v
           0..1          exactly 1             0..n
            |                |                  |
            v                v                  v
       single-result     single-result      getResultList()
       or bounded 2      query
            |                |
      +-----+------+     +---+----+
      |     |      |     |   |    |
      v     v      v     v   v    v
      0     1     2+     0   1   2+
      |     |      |     |   |    |
      v     v      v     v   v    v
    empty  T     ERROR  NOT  T   ERROR
                         FOUND
      \     /        \        /
       \   /          \      /
        \ /            v    v
      Optional<T>     Diagnose
                     query/data,
                     UNIQUE policy,
                     transaction
```

If the goal is "get the latest record" rather than uniqueness, branch to a separate contract with `ORDER BY ...` and limit one, with explicitly defined empty behavior.

---

## 48. Summary

1. **`NoResultException` indicates `getSingleResult()` returned 0 results; `NonUniqueResultException` indicates more than one result** per the JPA Query API.
2. **Zero results is not always an error**. Under a `0..1` contract, return `Optional.empty()`; under `exactly 1`, translate to domain not-found.
3. **Multiple results do not always mean bad data**. If business rules allow multiple records, use `getResultList()` instead of `getSingleResult()`.
4. **Do not swallow `NonUniqueResultException`** in unique lookups. It can reveal an incorrect query shape or a violated invariant/constraint.
5. **`setMaxResults(1)` does not protect uniqueness**. A limit of two results can help detect multiple matches in simple queries, yet DB UNIQUE is still needed.
6. **`getSingleResultOrNull()` in Jakarta Persistence 3.2+** expresses absence without throwing NoResult; NonUnique still applies when multiple exist.
7. **`EntityManager.find()` by primary key has an entity-or-null contract**; do not equate it with a JPQL single-result query.
8. **COUNT over an empty set usually returns 0, while SUM/AVG/MIN/MAX can return null** without GROUP BY; distinguish scalar null from no result.
9. **JOINs, fetch joins, and DTO projections affect result cardinality**; DISTINCT does not replace database uniqueness.
10. **Unique constraints, tenant scoping, soft-delete filters, and normalization must align with the query contract**.
11. **JPA NoResult/NonUnique do not mark a transaction rollback-only per spec**, yet Spring `@Transactional` may roll back when unchecked exceptions escape a proxy.
12. **Read-replica lag and eventual consistency can make NoResult temporary**; retries are only justified with an explicit consistency policy.
13. **Do not turn every exception into null/empty**, as doing so hides DB, mapping, timeout, or constraint violations.
14. **Do not repair duplicates inside a catch block**; diagnosis, remediation migrations, and uniqueness constraints are separate workflows.
15. **Test 0, 1, multiple results, and rollback semantics** against a real provider/database.

The decisive takeaway of this lesson is: **before choosing `getSingleResult()` or writing `catch`, describe the query contract precisely**. Once the contract is clear, `NoResultException` can become `Optional.empty()` or a contextual not-found, while `NonUniqueResultException` serves as a signal to inspect the query, data, and uniqueness constraints—instead of being hidden behind a randomly selected record.
