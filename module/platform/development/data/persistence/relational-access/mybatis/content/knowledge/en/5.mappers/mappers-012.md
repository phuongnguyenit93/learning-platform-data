# Designing Contracts When Data Is Not Found or Results Are Duplicated

## Lesson Objectives

What should a Mapper finding a customer by email return when no data exists? If two customers match the condition, should it pick the first element? The answer lies in more than the Java return type: it involves expected result cardinality, SQL structure, result mapping, data constraints, and business meaning.

This lesson belongs to the **Mapper** chapter of the **MYBATIS** module. The goal is designing clear query contracts in Java applications that actively write SQL, while connecting with `SqlSession`, `resultMap`, transactions, caching, testing, and Spring Boot integration.

After this lesson, you will be able to:

- Distinguish a query expecting one result from one returning a result set.
- Choose between nullable objects, `Optional<T>`, and `List<T>`.
- Explain when MyBatis returns `null`, an empty list, or throws `TooManyResultsException`.
- Distinguish data violating uniqueness from multiple rows caused by a JOIN.
- Avoid using `LIMIT 1`, `DISTINCT`, or taking the first item to mask a flawed contract.
- Place responsibilities properly across Mappers, services, and database constraints.

## 1. Contracts Start from Expected Result Cardinality

Before writing a Mapper, answer: how many objects is the query condition allowed to match?

| Expected Count | Meaning | Typically Suitable Return Type |
|---|---|---|
| 0 or 1 | May not exist yet | `Optional<Customer>` or nullable `Customer` |
| Exactly 1 | Business requires existence | Mapper returns 0..1; service checks and errors if absent |
| 0 to many | Result set may be empty | `List<Customer>` |
| 1 to many | Business requires at least one item | Mapper returns list; service checks non-empty |
| One ordered selection | E.g., latest record | Query with clearly defined ordering and row limit |

"Exactly 1" is a business expectation, not something MyBatis guarantees simply because a method is named `getRequiredCustomer`.

Similarly, `Optional<Customer>` expresses one result that may be absent. It does not permit arbitrarily discarding extra results when SQL returns multiple objects.

## 2. Single-Result Query Behavior in MyBatis

For a standard SELECT Mapper returning one object:

```java
Customer findById(@Param("id") long id);
```

MyBatis uses its single-result query mechanism. In principle:

```text
No mapped result       → returns null
One mapped result      → returns that result
Multiple mapped results → throws TooManyResultsException
```

Example via `SqlSession` API:

```java
Customer customer = session.selectOne(
    "example.CustomerMapper.findById",
    101L
);
```

The core MyBatis exception class is `org.apache.ibatis.exceptions.TooManyResultsException`. Through Spring or application layers, the exception may be wrapped or translated by integration mechanisms; read the full cause chain.

### 2.1. MyBatis Does Not Automatically Pick the First Element

If a standard query maps to two customers, MyBatis does not default to returning the first customer for a method returning a single `Customer`.

This is a useful signal: query conditions, schema, or contract do not align. Swallowing the exception and returning null destroys the ability to distinguish "no customer" from "broken data or query."

### 2.2. Not Found Differs from Execution Failure

| Situation | Meaning |
| --- | --- |
| Query succeeds, no results | Absence state per contract |
| Query succeeds, too many results | Cardinality contract violated |
| Invalid SQL, lost connection, timeout | No reliable query conclusion |

Do not collapse all three cases into `Optional.empty()` or the same "not found" response. A database failure does not prove a record does not exist.

## 3. Choosing Nullable Object vs. Optional

### 3.1. Returning a Nullable Object

```java
Customer findByTenantAndEmail(
    @Param("tenantId") long tenantId,
    @Param("email") String normalizedEmail
);
```

The caller must check:

```java
Customer customer = mapper.findByTenantAndEmail(7L, "demo@example.test");
if (customer == null) {
    // Handle not-found state per application contract.
}
```

This fits existing codebases well, though potential absence must be documented or expressed through project nullability conventions. If a caller accesses `customer.getId()` immediately, a `NullPointerException` can occur far from the query site.

### 3.2. Returning Optional

```java
Optional<Customer> findByTenantAndEmail(
    @Param("tenantId") long tenantId,
    @Param("email") String normalizedEmail
);
```

In standard Mapper mechanisms supporting `Optional`, MyBatis executes a single-result query and represents absence as `Optional.empty()`.

```java
Optional<Customer> result = mapper.findByTenantAndEmail(
    7L,
    "demo@example.test"
);
```

Cardinality rules remain identical:

| Outcome | Nullable Object | Optional |
|---|---|---|
| No object | `null` | `Optional.empty()` |
| One object | `Customer` | `Optional.of(customer)` |
| Multiple objects | Exception | Exception |

`Optional` surfaces absence in the signature. It does not replace unique constraints and does not handle connection errors.

### 3.3. Do Not Use an Empty Object to Pretend "Not Found"

Avoid an implicit contract such as:

```java
return customer == null ? new Customer() : customer;
```

Callers struggle to tell whether a `Customer` with a null ID means not found, incomplete data, or an unsaved new object. If the application needs a dedicated status, model it explicitly via `Optional`, structured business result types, or an appropriate service exception.

## 4. An Empty List Is a Valid Outcome for Multi-Row Queries

```java
List<Customer> findAllByTenant(@Param("tenantId") long tenantId);
```

In MyBatis's standard list SELECT flow, no results are represented by an empty list. Callers should not have to check both `null` and `isEmpty()` just to handle zero elements, unless an application layer or custom extension altered that contract.

```java
List<Customer> customers = mapper.findAllByTenant(7L);
if (customers.isEmpty()) {
    // No customers within search scope.
}
```

`List<Customer>` holds multiple results. It does not automatically deduplicate by ID, email, or `equals()`.

Do not choose `Optional<List<Customer>>` merely to represent zero items. An empty list already expresses that state. If another business state exists—such as "data source unauthorized"—model that state deliberately.

## 5. Be Careful with Primitives and Scalar Queries

### 5.1. A SELECT Returning No Rows Does Not Become 0

```java
int findScore(@Param("id") long id);
```

If the SELECT statement yields no result and the single-result mechanism returns null, the Mapper cannot return null for primitive `int`. Instead of turning into 0, the call may fail with a binding error.

If missing data is valid, consider:

```java
Integer findScore(@Param("id") long id);
```

or an Optional contract supported by your version and integration setup.

### 5.2. COUNT and Other Aggregates Behave Differently

```sql
SELECT COUNT(*)
FROM customers
WHERE tenant_id = ?
```

Zero matching customers still produces one result row with count 0. This is not "zero result rows."

Meanwhile:

```sql
SELECT MAX(score)
FROM customer_scores
WHERE tenant_id = ?
```

can return one row containing SQL NULL when no matching values exist. Adding `GROUP BY` can produce zero groups when no rows match, returning zero rows.

Do not apply "aggregates always return 0" to every SQL statement.

### 5.3. One Row with a NULL Column vs. Zero Rows Are Two Distinct States

If a query returns only a single nullable column, a Java null result cannot distinguish two cases:

```text
No record exists
Record exists, but column value is NULL
```

`Optional<String>` also cannot preserve that distinction if scalar null is represented as empty.

When distinguishing them matters, query an object containing a non-null identifier alongside the nullable value:

```sql
SELECT id, nickname
FROM customers
WHERE id = ?
```

An object with an ID confirms the record exists; its `nickname` property can independently be null. Configure mappings appropriately rather than relying on a single nullable scalar to infer existence.

## 6. Example of a 0..1 Contract by Tenant and Email

### 6.1. Defining Uniqueness in the Database

PostgreSQL example:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email_normalized VARCHAR(255) NOT NULL,
    UNIQUE (tenant_id, email_normalized)
);
```

Uniqueness belongs to the pair `(tenant_id, email_normalized)`, not email globally across the entire system. Two different tenants can have the same email under this contract.

`email_normalized` is normalized according to an agreed application policy. Do not assume all systems share identical casing, Unicode normalization, or email comparison rules. Query conditions and constraints must align with that policy.

`NOT NULL` on business key columns avoids ambiguity in how UNIQUE constraints treat NULLs, which varies by DBMS.

### 6.2. JavaBean

```java
package example;

public class Customer {
    private Long id;
    private Long tenantId;
    private String emailNormalized;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public String getEmailNormalized() { return emailNormalized; }
    public void setEmailNormalized(String emailNormalized) {
        this.emailNormalized = emailNormalized;
    }
}
```

### 6.3. Mapper Interface

```java
package example;

import java.util.List;
import java.util.Optional;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Optional<Customer> findByTenantAndEmail(
        @Param("tenantId") long tenantId,
        @Param("email") String normalizedEmail
    );

    List<Customer> findAllByTenant(@Param("tenantId") long tenantId);
}
```

### 6.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerResultMap" type="example.Customer">
        <id property="id" column="id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="emailNormalized" column="email_normalized"/>
    </resultMap>

    <select id="findByTenantAndEmail" resultMap="customerResultMap">
        SELECT id, tenant_id, email_normalized
        FROM customers
        WHERE tenant_id = #{tenantId}
          AND email_normalized = #{email}
    </select>

    <select id="findAllByTenant" resultMap="customerResultMap">
        SELECT id, tenant_id, email_normalized
        FROM customers
        WHERE tenant_id = #{tenantId}
        ORDER BY id
    </select>
</mapper>
```

`resultMap` points to the element type `Customer`, not `Optional<Customer>` or `List<Customer>`. The Mapper handles the outer return wrapper around the mapped result.

Do not add `LIMIT 1` to a unique lookup just to avoid seeing duplicate-row errors. Schema and SQL conditions must enforce and express uniqueness first.

## 7. Services Turn "Not Found" into Business Requirements

The same 0..1 Mapper can serve two needs:

- A search screen that accepts zero results.
- A workflow operating on a customer that must exist within an authorized scope.

The Mapper does not need to decide whether to return HTTP 404, skip work, or prompt creation. That decision belongs to the application layer.

Example business exception:

```java
package example;

public class CustomerNotFoundException extends RuntimeException {
    public CustomerNotFoundException() {
        super("Customer not found within requested scope");
    }
}
```

Service using plain MyBatis:

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory factory;

    public CustomerService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public Customer requireByEmail(long authorizedTenantId,
                                   String normalizedEmail) {
        if (normalizedEmail == null || normalizedEmail.trim().isEmpty()) {
            throw new IllegalArgumentException("Email cannot be empty");
        }

        try (SqlSession session = factory.openSession()) {
            CustomerMapper mapper = session.getMapper(CustomerMapper.class);
            return mapper.findByTenantAndEmail(
                authorizedTenantId,
                normalizedEmail
            ).orElseThrow(CustomerNotFoundException::new);
        }
    }
}
```

Assume `factory` is configured and the Mapper is registered. `authorizedTenantId` must originate from an authorization-checked context, not be trusted merely because the caller named the parameter that way.

The example uses flat objects without lazy relations requiring an open session after return. If mappings expand, revisit data and session lifecycles.

The service translates only the empty state into a not-found error. It does not catch all exceptions and assign the same meaning. Duplicate results, timeouts, or connection failures must be handled according to the actual failure class.

With Spring Boot, you can use injected Mappers and Spring-managed transactions. Do not manually open sessions as in this plain example inside an integrated path without knowing who owns resource management.

## 8. Where Can Duplicate Results Come From?

### 8.1. Query Condition Missing Part of the Business Key

If uniqueness is `(tenant_id, email_normalized)` yet SQL only has:

```sql
WHERE email_normalized = ?
```

then two results from two tenants are not invalid data per the schema. The query itself is missing the scope required by the 0..1 contract.

Fix by adding the right condition and authorization check, not by adding `DISTINCT` or picking an arbitrary tenant.

### 8.2. Schema Does Not Enforce Uniqueness

A legacy system might check before INSERT without a UNIQUE constraint. Two concurrent requests both see the email absent and both insert.

```text
A checks → absent
B checks → absent
A inserts
B inserts
```

Pre-read checks do not eliminate race windows. Database constraints protect at write time, including writes coming from outside the current application.

If adding UNIQUE to existing data, run a process to identify and reconcile duplicates before applying the constraint. Never delete a record automatically just because it appeared second in a query.

### 8.3. JOIN Multiplies Rows

A customer with three tags produces three rows when joined:

```sql
SELECT c.id, c.tenant_id, c.email_normalized, t.tag_text
FROM customers c
LEFT JOIN customer_tags t ON t.customer_id = c.id
WHERE c.id = ?
```

Three physical rows do not necessarily represent three different customers. Determine whether the mapping target is a flat object per row or a parent object holding a collection.

### 8.4. Effective-State Conditions or Historical Data Not Modeled Clearly

For example, a table stores multiple customer versions yet the query fails to filter for the active version. If business logic requires the current version, design a status or version model with appropriate constraints. If full history is needed, a list return type may be the right choice.

"Multiple rows" is only a symptom; determine whether multiple rows are valid or a contract violation.

## 9. SQL Row Count and Mapped Object Count Can Differ

When a query uses nested result mapping, MyBatis can combine multiple rows into one parent object holding a collection. Thus, the single-result query rule applies to mapped objects, not raw SQL row counts.

Suppose:

```java
public class CustomerWithTags {
    private Long id;
    private java.util.List<String> tags;
    // Appropriate constructor and getters/setters for id and tags.
}
```

Illustrative result map:

```xml
<resultMap id="customerWithTagsMap" type="example.CustomerWithTags">
    <id property="id" column="customer_id"/>
    <collection property="tags" ofType="java.lang.String"
                notNullColumn="tag_text">
        <result column="tag_text"/>
    </collection>
</resultMap>
```

Query:

```xml
<select id="findWithTags" resultMap="customerWithTagsMap">
    SELECT c.id AS customer_id, t.tag_text
    FROM customers c
    LEFT JOIN customer_tags t ON t.customer_id = c.id
    WHERE c.id = #{id}
    ORDER BY t.tag_text
</select>
```

The example assumes the tags table has `customer_id` and `tag_text` organized appropriately. Aliases and the `<id>` element define parent identity so multiple tag rows for the same customer collapse into the expected structure.

If the query maps to one parent, a method returning a single `CustomerWithTags` fits even though SQL produces multiple rows. If two distinct parents appear, the single-result contract is still violated.

Do not abuse nested result mapping as a trick to merge distinct customer records sharing an email. Parent identity must be accurate; wrong ID configuration hides data or merges collections incorrectly.

When paginating or limiting rows over a JOIN, additional design is needed: physical row limits can truncate a parent's child collection. Do not add `LIMIT 1` to this example if the goal is reading all tags.

## 10. LIMIT 1 Is Only Right When the Contract Is Picking One Result

### 10.1. Hiding Uniqueness Bugs

```sql
SELECT id, tenant_id, email_normalized
FROM customers
WHERE email_normalized = ?
LIMIT 1
```

If email is expected to be unique while SQL omits tenant or data is already duplicated, this limit merely hides the duplication during the call. Without `ORDER BY`, which record gets chosen lacks clear business ordering as well.

### 10.2. Selecting the Latest Record

A different contract is:

> Among a customer's login events, select the latest one; if none exist, return empty.

With PostgreSQL:

```sql
SELECT id, customer_id, occurred_at
FROM login_events
WHERE customer_id = ?
ORDER BY occurred_at DESC, id DESC
LIMIT 1
```

Here multiple events are valid. `LIMIT 1` accurately implements picking one event by order. Column `id` provides a tie-breaker when multiple events share the same timestamp; schema must clarify timestamp semantics and nullability.

Mapper naming should reflect selection, such as `findLatestLogin`, rather than implying an inherently unique key.

## 11. DISTINCT, Set, and Map Do Not Enforce Uniqueness Contracts

### 11.1. DISTINCT Applies Only to Selected Columns

```sql
SELECT DISTINCT c.id, c.tenant_id, c.email_normalized
FROM customers c
JOIN customer_tags t ON t.customer_id = c.id
WHERE t.tag_text IN (?, ?)
```

If the goal is a list of customers matching tags, deduplicating identical parent rows caused by the JOIN can be sensible.

However, two customers with different IDs sharing an email remain two distinct rows. Adding a tag column to the SELECT list can also prevent rows from being identical under DISTINCT.

Decide result structure first and write suitable SQL, rather than sprinkling DISTINCT everywhere to make exceptions disappear.

### 11.2. Set May or May Not Hide Duplicates Per equals/hashCode

If collecting results into a `Set`, deduplication depends on the object's `equals()` and `hashCode()`. It does not automatically deduplicate by database business keys.

Even if a `Set` reduces element count, you still must understand why input produced multiple rows and which elements were considered equal. Do not swap collections to dodge uniqueness checks.

### 11.3. Map Can Overwrite by Key

Mappers returning a Map via `@MapKey` construct keyed result collections, distinct from returning a single row as a Map.

If multiple objects share the map key value, entries can overwrite one another during collection. A single-entry Map does not prove the query originally returned only one object.

If the application must detect duplicate keys while building a Map, design an explicit validation check or collector with a clear error policy; do not assume `@MapKey` replaces UNIQUE.

## 12. Transaction Boundaries and Concurrent Data

Even if a query just returned a customer, that record can be modified or deleted before the next operation without proper concurrency design.

Example:

```text
A reads and finds customer
B deletes customer and commits
A updates by ID → count 0
```

Thus, after finding a record, write operations must still check conditions and affected row counts per contract. Optimistic locking, row locks, or appropriate isolation levels are chosen based on business needs.

Similarly, checking "email does not exist yet" does not guarantee a subsequent INSERT will succeed. UNIQUE can still reject it due to a valid concurrent write.

Do not hold long transactions just to avoid thinking about missing-data cases. Long transactions increase resource lock duration and contention. Choose mechanisms protecting the exact invariants at stake.

Caching can also affect observed results. An absent or present result from cache does not prove the latest state across all writers. Verification must account for session, cache, and read sources.

## 13. Handling Errors Without Losing Necessary Information

### Not-Found State

The service may return empty, skip work per policy, or throw a business exception. The API layer decides responses aligning with contract and access policies.

Never return details indicating data exists in another tenant just to explain why a query within the current tenant found nothing. Responses must respect what the caller is authorized to know.

### Multi-Result Contract Violations

Log statement ID, context labels, and reproduction conditions at an appropriate level. Avoid logging raw personal data or full emails unnecessarily.

Errors may be translated into an application exception describing an integrity or query problem while preserving the root cause for diagnostics. Never pick an arbitrary result and treat the operation as successful.

### Execution Failures

Timeouts, lost connections, or SQL errors must be handled as operational errors. Any retries must respect operation idempotency and defined policy. Do not convert them into not-found states.

In MyBatis–Spring, exceptions may be translated by the integration layer. When catching specific exception classes, verify the exception type at the actual usage boundary rather than relying solely on core exception names seen in plain examples.

## 14. Testing Result Cardinality Contracts

| Case | What to Verify |
|---|---|
| No record for search key | Null or `Optional.empty` per chosen signature |
| Exactly one record | Object has right ID, tenant, and values |
| Multiple mapped results in single-result query | Contract violation reported; first element not returned |
| List with zero elements | Empty list per standard contract |
| Scalar column with SQL NULL | Distinguished from missing row if business requires |
| Same email in two tenants | Tenant-scoped query returns proper scope |
| One-parent to many-children JOIN | Complete collection; parent not duplicated or wrongly merged |
| Latest-selection query with timestamp ties | Secondary order guarantees deterministic choice |
| Concurrent writes on unique key | Constraint prevents invalid duplicate data |
| Lost connection or SQL error | Not turned into not found |

When the schema already enforces UNIQUE on a business key, do not break that constraint in a shared database just to create a duplicate test case. You can test multi-result handling with a valid broader-condition query on isolated data, or in a fixture/environment tailored to legacy unconstrained data.

To verify the specific contract of an email lookup, gather explicit evidence that SQL conditions and unique constraints match. Mocking a Mapper to return empty tests service branches, but does not prove SQL scopes by tenant, `resultMap` is accurate, or constraints hold under concurrency.

Testing against the target DBMS is important for NULL semantics, string comparisons, collations, sorting, and limit syntax.

## 15. Misconceptions to Avoid

**"Optional handles duplicate data automatically."** Optional expresses possible absence; it does not choose one object among many.

**"Not found is always an error."** This depends on business rules. A search may validly return empty, whereas a required lookup by ID may need to error.

**"A List returning multiple rows means data is duplicated."** Multiple results may match the contract. Identify the result unit and identity key.

**"With UNIQUE, a single-result query can never return multiple results."** SQL may omit part of the key, JOINs can multiply rows, or the query might not apply the condition you assumed.

**"Switching to Map or Set fixes uniqueness."** Those structures have their own collection rules and can silently drop or overwrite entries; they do not replace schema design.

**"Adding LIMIT 1 is how you fix TooManyResultsException."** Only valid when the contract truly means selecting one record by a defined order. For uniqueness contracts, diagnose why multiple results occurred.

## 16. Self-Check

1. Will a Mapper returning `Optional<Customer>` accept two customers and pick one?
2. Why might a SELECT returning a nullable scalar fail to distinguish zero rows from one row containing NULL?
3. The unique constraint is `(tenant_id, email_normalized)`. Does SQL filtering only by email have a 0..1 contract?
4. A JOIN produces three rows for one customer. Does that always trigger `TooManyResultsException`?
5. When is `ORDER BY ... LIMIT 1` sound design?
6. Why should you not catch a lost-connection error and return `Optional.empty()`?
7. Does a Map containing one key prove the input dataset had only one object?

### Suggested Answers

1. No. Single-result queries still raise an error when multiple mapped results occur.
2. Both can turn into Java null. When distinction is needed, query an object with an identifier alongside the nullable column.
3. Not guaranteed. Multiple tenants can legally share the same email per schema.
4. Not always. Nested result mapping can collapse multiple rows into one parent object; inspect the actual mapping structure.
5. When the requirement is selecting one record by criteria—such as the latest event—and tie-breaking order is clearly designed.
6. Because an execution failure does not prove data is absent; converting it corrupts the contract and hides incidents.
7. No. Objects with duplicate keys may have overwritten one another during collection.

A clear query contract states expected result count, how absence is represented, and how excess results are handled. Java return types, SQL conditions, result mappings, and database constraints must express the same rule so the application handles data consistently.