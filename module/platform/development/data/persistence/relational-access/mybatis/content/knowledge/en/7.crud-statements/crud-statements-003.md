# Reading by Key and Handling Missing Data

## 1. Reading by Key Is an At-Most-One-Result Query

A common CRUD operation is fetching an object by its key: a customer by ID, an order by code, or a configuration entry by a unique business key.

In the **CRUD Statements** chapter of the **MYBATIS** module, this operation must be designed on both sides:

- The SQL must identify the right object based on a key and relevant visibility conditions.
- The return type must be able to express the case where no matching record exists.

A primary key guarantees there are no two rows with the same key, but it does not guarantee a row matching the input key always exists. Therefore, the normal data contract for a lookup-by-key query is **0–1 results**.

MyBatis lets the Java application explicitly write SQL and map parameters and results back to objects. The application must clearly decide whether "not found" is a normal outcome, a business error, or a different control branch.

## 2. Three States That Must Be Distinguished

| State | Meaning | Typical Handling |
| --- | --- | --- |
| One result | A row satisfies the key and query conditions | Return the mapped object |
| No result | No row satisfies all conditions | Return null / empty `Optional`, then apply business rules |
| Query could not execute | Connection, SQL, binding, mapping, or system error | Propagate error to the appropriate layer; do not disguise as not found |

In addition, if a query is designed for a single result but MyBatis produces multiple result objects, that is a cardinality contract error. Do not randomly pick one object to turn it into a success.

```mermaid
flowchart TD
    A[Receive input key] --> B[Validate key contract]
    B --> C[Execute key-lookup statement]
    C --> D{Execution outcome?}
    D -->|One object| E[Return data]
    D -->|No object| F[Return empty Optional or null]
    D -->|Error| G[Propagate execution error]
    D -->|Multiple objects violating contract| H[Expose query or mapping bug]
    F --> I[Business layer decides branch]
```

## 3. SQL Must Use All Required Key Parts

### 3.1. Single Key

If the table has primary key `id`:

```sql
SELECT id, email, display_name
FROM customer
WHERE id = ?
```

This condition selects at most one row of that table. In Mapper XML, the value is bound via a placeholder:

```xml
WHERE id = #{id, jdbcType=BIGINT}
```

Do not concatenate the ID or user strings directly into SQL. `#{...}` represents a parameter value, not an arbitrary SQL syntax fragment.

### 3.2. Composite Key

In a multi-tenant system, IDs may be unique only within each tenant. If the primary key is `(tenant_id, id)`, filtering only `id` is insufficient.

```sql
SELECT tenant_id, id, email, display_name
FROM customer
WHERE tenant_id = ?
  AND id = ?
```

Two rows with the same `id=101` in two different tenants are valid data in this schema. Changing the return type to a single object does not make SQL missing the tenant filter correct.

### 3.3. Business Keys Require Corresponding Constraints

A lookup-by-email method only has a reliable 0–1 contract if the email scope is genuinely unique by design, such as unique within each tenant.

A single run on sparse data is not enough to prove uniqueness. Place appropriate constraints in the database so the contract holds even under concurrent writes.

## 4. Two Ways to Represent Missing Data

### 4.1. Returning a Nullable Object

```java
Customer findById(@Param("id") long id);
```

With MyBatis's standard single-object query path:

- One object returns that object.
- No object returns null.
- Multiple objects throw an error such as `TooManyResultsException`.

Callers must check for null before using it:

```java
Customer customer = mapper.findById(101L);
if (customer == null) {
    return;
}
System.out.println(customer.getEmail());
```

This is a valid option when project conventions use null to represent not found and callers consistently follow that convention.

### 4.2. Returning Optional

```java
Optional<Customer> findById(@Param("id") long id);
```

In MyBatis 3, `Optional` is supported on Mappers: no result is represented by `Optional.empty()`, while a single object is wrapped in `Optional`.

The XML still maps `Customer`; do not set `resultType` to `Optional`. `Optional` expresses potential absence at the Java boundary.

```java
Optional<Customer> result = mapper.findById(101L);
result.ifPresent(customer -> System.out.println(customer.getEmail()));
```

If business logic requires the object to exist:

```java
Customer customer = mapper.findById(101L)
    .orElseThrow(() -> new IllegalStateException("Không tìm thấy khách hàng"));
```

The two signatures above are alternatives. You cannot declare both in the same interface differing only by return type.

### 4.3. Optional Does Not Mask Multi-Result Errors

`Optional` represents 0–1; it does not mean MyBatis automatically takes the first element if SQL returns multiple objects. If conditions are not unique or a join produces the wrong result shape, fix the query/mapping or change the actual contract to a list.

## 5. Example: Reading a Customer by Tenant and ID

### 5.1. Rules of the Example

The query only returns customers that have not been soft-deleted within the specified tenant. Absence can mean:

- The key never existed.
- The ID exists, but belongs to another tenant.
- The row has been marked soft-deleted.

All of these mean "no matching result for the query," which does not necessarily prove there is no physical row with that ID anywhere in the database.

The input tenant must come from an authorized context in a real application. SQL conditions do not by themselves authenticate the caller's permissions.

### 5.2. Schema and Fixture

```sql
CREATE TABLE customer (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    email VARCHAR(200) NOT NULL,
    display_name VARCHAR(100),
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, email)
);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (7, 101, 'lan@example.test', 'Lan Nguyễn', FALSE);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (8, 101, 'mai@example.test', 'Mai Trần', FALSE);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (7, 102, 'an@example.test', NULL, FALSE);

INSERT INTO customer (tenant_id, id, email, display_name, deleted)
VALUES (7, 103, 'old@example.test', 'Khách hàng cũ', TRUE);
```

The example uses standard SQL with `BOOLEAN` such as H2 or PostgreSQL. For engines representing booleans differently, adjust the column type and expression according to the actual driver/schema.

Expected results table:

| Tenant | ID | Result |
| --- | --- | --- |
| 7 | 101 | Customer Lan |
| 8 | 101 | Customer Mai |
| 7 | 102 | Customer exists, but `displayName` is null |
| 7 | 103 | Empty `Optional` because soft-deleted |
| 7 | 999 | Empty `Optional` because no matching row |
| 9 | 101 | Empty `Optional` in tenant 9 |

### 5.3. Result Object

```java
package com.example.domain;

public class Customer {
    private Long tenantId;
    private Long id;
    private String email;
    private String displayName;

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
}
```

The object contains non-null keys when the row exists. This also makes the example clearly distinguish a row with a null name from having no customer at all.

### 5.4. Mapper Interface

```java
package com.example.persistence;

import java.util.Optional;
import com.example.domain.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Optional<Customer> findVisibleByKey(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId
    );
}
```

The method name refers to the "visible" scope so Mapper consumers know this is not querying all physical rows, including soft-deleted ones.

### 5.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="customerResult" type="com.example.domain.Customer">
    <id property="tenantId" column="tenant_id"/>
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="displayName" column="display_name"/>
  </resultMap>

  <select id="findVisibleByKey" resultMap="customerResult">
    SELECT tenant_id, id, email, display_name
    FROM customer
    WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
      AND id = #{customerId, jdbcType=BIGINT}
      AND deleted = FALSE
  </select>
</mapper>
```

The `resultMap` describes `Customer`, while `Optional` is handled at the Mapper boundary. The two `@Param` annotations keep the XML parameter names explicit and independent of whether the compiler retains Java parameter names.

The query explicitly selects the needed columns, including the entire key. `LIMIT 1` is unnecessary because the primary key already restricts the table to at most one row.

## 6. Loading the Mapper and Calling the Query in Standalone MyBatis

Register the XML in the configuration:

```xml
<mappers>
  <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

This assumes `mybatis-config.xml` also has a suitable data source and transaction manager, MyBatis/JDBC driver dependencies are present, and the schema is prepared in the test database.

Factory initialization code can look like:

```java
SqlSessionFactory factory;
try (InputStream input =
        Resources.getResourceAsStream("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder().build(input);
}
```

`InputStream` belongs to `java.io`, `Resources` belongs to `org.apache.ibatis.io`, and the factory/session types belong to `org.apache.ibatis.session`.

Short-lived read session call:

```java
Optional<Customer> result;
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    result = mapper.findVisibleByKey(7L, 101L);
}

if (result.isPresent()) {
    Customer customer = result.get();
    System.out.println(customer.getDisplayName());
} else {
    System.out.println("Không có khách hàng phù hợp");
}
```

The example returns a fully loaded flat object, so callers can access those properties after the session closes. If an object has lazy associations or streamed results, inspect its lifecycle separately rather than applying this pattern mechanically.

This is a standard read-only query; there is no need to commit after every lookup just to receive an object. Locking reads or reads with side effects that modify data are different cases needing appropriate transaction boundaries.

## 7. Placing the "Must Exist" Rule in the Business Layer

Having the Mapper return an empty `Optional` lets upper layers decide actively. Some places need to show "not available yet," while others must halt the operation.

Business exception example:

```java
package com.example.service;

public class CustomerNotFoundException extends RuntimeException {
    public CustomerNotFoundException(long tenantId, long customerId) {
        super("Không tìm thấy khách hàng trong phạm vi yêu cầu: tenantId="
            + tenantId + ", customerId=" + customerId);
    }
}
```

Standalone MyBatis service:

```java
package com.example.service;

import java.util.Objects;
import java.util.Optional;
import com.example.domain.Customer;
import com.example.persistence.CustomerMapper;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class CustomerReader {
    private final SqlSessionFactory factory;

    public CustomerReader(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public Optional<Customer> findVisible(long tenantId, long customerId) {
        validateKey(tenantId, customerId);
        try (SqlSession session = factory.openSession()) {
            return session.getMapper(CustomerMapper.class)
                .findVisibleByKey(tenantId, customerId);
        }
    }

    public Customer requireVisible(long tenantId, long customerId) {
        return findVisible(tenantId, customerId)
            .orElseThrow(() ->
                new CustomerNotFoundException(tenantId, customerId));
    }

    private static void validateKey(long tenantId, long customerId) {
        if (tenantId <= 0 || customerId <= 0) {
            throw new IllegalArgumentException("Khóa phải là số dương");
        }
    }
}
```

The positive-key check is an input convention of the example, not an automatic MyBatis rule for all numeric IDs. If the domain allows 0, negative numbers, or string keys, validate according to the corresponding contract.

`findVisible` serves callers that tolerate absence. `requireVisible` serves workflows that cannot proceed without a customer. Both share the same query, keeping the SQL rules in one place.

If an input ID is a nullable `Long`, check for null before unboxing to `long`. Do not let a `NullPointerException` from unboxing be mistaken for a "not found" result.

## 8. Do Not Create Dummy Objects to Replace Missing Results

An error-prone approach is:

```java
Customer customer = mapper.findById(999L);
if (customer == null) {
    customer = new Customer();
}
```

An empty object can be interpreted by downstream layers as a real customer with incomplete data. Null IDs, null emails, or default values will surface later, making the root cause harder to trace.

If the UI needs a default display state, represent that state in the appropriate layer. Do not fabricate dummy entities that erase the fact that the query found no data.

Similarly, returning an empty `Optional` inside `catch (Exception)` for all errors is semantically wrong:

```java
// Anti-pattern: execution failures are turned into absence.
try {
    return mapper.findVisibleByKey(tenantId, customerId);
} catch (Exception failure) {
    return Optional.empty();
}
```

If the connection drops or SQL fails, the caller needs to know the read failed. Turning errors into "no customer" can cause the application to create duplicate data, display incorrect state, or skip an operation that should be retried by policy.

## 9. No Row Differs from a Column Having a NULL Value

In the sample data:

- `(7, 102)` has a row with ID and email, but `display_name` is SQL NULL.
- `(7, 999)` has no matching row.

Returning the full `Customer` from the Mapper distinguishes the two cases:

```java
Optional<Customer> result = mapper.findVisibleByKey(7L, 102L);
if (result.isPresent()) {
    Customer customer = result.get();
    // customer exists; displayName may be null.
    System.out.println(customer.getId());
}
```

If you write a query selecting only a single nullable column:

```java
String findDisplayNameByKey(...);
```

then null can represent both "no row" and "row exists with a null name column," depending on the mapping path. `Optional<String>` also does not automatically preserve the distinction between the two scenarios when the mapped value is null.

When business logic needs to distinguish row existence, return a projection with a key or an object carrying sufficient fields. Do not use a single nullable column as the sole proof of existence.

With complex `resultMap`s, behavior for a row where every mapped value is null also depends on empty-object creation settings. Key-based examples should select at least a non-null key and be tested on real data to avoid that ambiguity.

## 10. Reading by Key Should Not Run Two Unnecessary Queries

A common pattern is:

```text
SELECT COUNT(*) by key
if count > 0:
    SELECT data by key
```

If the goal is to retrieve `Customer`, a query returning `Optional` already communicates both the data and potential absence. Adding `COUNT` increases round-trips and provides no guarantee under every isolation level that the row still exists between the two SQL statements.

If you only need a yes/no existence answer, you can design a dedicated existence query tailored to the database engine. But do not run an existence check only to immediately fetch the same object afterward without a clear reason.

Likewise, do not fetch a whole list and grab the first element to simulate a key lookup. The SQL must express the exact condition, while the single-result contract exposes bugs when unexpectedly many objects are returned.

## 11. Read-Then-Write Can Still Face Concurrency

A query finding a customer does not guarantee that customer remains unchanged until a subsequent write runs. Another transaction may update, soft-delete, or delete the row between steps depending on the isolation level and locks in use.

Consequences to consider:

- A subsequent `UPDATE` after reading must still carry proper conditions and check the result according to the driver/statement contract.
- If using optimistic locking, include the version or expected state in the write condition.
- If row locking is needed, choose `SELECT ... FOR UPDATE` appropriate for the database engine and keep it within suitable transaction boundaries.
- Do not assume a locking query locks the absence of a row the same way across every database.

Another risky pattern is "if not found, insert." Two threads can both observe absence and both attempt to create the row. Unique constraints and appropriate concurrency handling or upsert are required; an empty `Optional` is not a synchronization lock.

This lesson focuses on reading by key. Locking options and conditional writes must be designed according to business needs, rather than adding `FOR UPDATE` to every query just to avoid defining boundaries.

## 12. Caching Affects How Absence Is Observed

Within the same session using `SESSION` local cache, MyBatis can reuse the result of a query with the same key and execution details. Empty results can also be reused within the corresponding cache mechanism.

For example, one session reads and does not see a customer yet, while another connection just created that customer. Calling the Mapper again in the old session should not by default be assumed to perform a fresh read from the database.

To diagnose, check:

1. Whether the local cache is serving the result.
2. Whether the namespace has a second-level cache and the statement uses it.
3. Whether the database transaction holds a snapshot causing fresh reads to still see old state.

`session.clearCache()` only clears the local cache; it does not change isolation or clear every second-level cache. Opening a new session separates the local cache, though the remaining layers must still be considered.

When testing "create then read back," complete the creation transaction and use an appropriate verification scope. Do not treat an object in the same session as proof that data is committed and visible from another transaction.

## 13. When Using JOINs, Check the Root Object Count

A key-lookup `SELECT` can be extended with joins to fetch child relationships. If a customer has many orders, SQL can return multiple rows even though there is only one root customer.

There are two distinct designs here:

- Return `Customer` with an orders collection, using an appropriate `resultMap` so MyBatis assembles multiple rows into one root object.
- Return a flat projection list if the caller genuinely wants each joined row.

Do not pick an arbitrary row or add `DISTINCT` just to make a single-object method pass. Understand that the SQL row count and post-mapping object count are not always identical.

For a minimal key-lookup flow, complete the single-table query first. Then expand relationships and verify `<id>` identification, collections, and cardinality separately.

## 14. Spring Boot Integration and the Result-Returning Layer

In applications using MyBatis–Spring, services typically inject framework-managed Mappers instead of opening sessions manually as in standalone Java examples.

```java
@Service
public class CustomerQueryService {
    private final CustomerMapper mapper;

    public CustomerQueryService(CustomerMapper mapper) {
        this.mapper = mapper;
    }

    public Optional<Customer> findVisible(long tenantId, long customerId) {
        return mapper.findVisibleByKey(tenantId, customerId);
    }
}
```

This snippet assumes the Mapper is scanned and wired to the right factory/data source. Apply input validation and transaction boundaries per project conventions, especially if the query has lazy relationships or is part of a multi-step operation.

If this backs an HTTP API, the transport layer can translate absence into an appropriate response, such as 404 for a resource not found according to the API contract. That decision does not live in the SQL Mapper and must align with how the application handles authorization, soft deletion, and allowed information disclosure.

Do not catch all query exceptions to return a "not found" response. Execution failures must be handled separately from valid queries that return no data.

## 15. Verifying with Fixtures Capable of Catching Scope Bugs

Cases to test for the example Mapper:

| Case | What Must Be Asserted |
| --- | --- |
| Key `(7,101)` | `Customer` present; ID/tenant/email and name match Lan |
| Key `(8,101)` | `Customer` belongs to tenant 8, not mixed with tenant 7 data |
| Non-existent key | Empty `Optional`, no dummy object created |
| Soft-deleted key | Empty `Optional` per visible condition |
| Null display name | `Customer` still exists, only `displayName` is null |
| Invalid input | Rejected per input contract before querying if specified by service |
| SQL or data source error | Error is exposed, not converted into empty `Optional` |

A verification snippet could be:

```java
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    Customer lan = mapper.findVisibleByKey(7L, 101L)
        .orElseThrow(() -> new IllegalStateException("Thiếu Lan trong fixture"));
    if (!"lan@example.test".equals(lan.getEmail())) {
        throw new IllegalStateException("Sai khách hàng theo khóa");
    }

    Customer an = mapper.findVisibleByKey(7L, 102L)
        .orElseThrow(() -> new IllegalStateException("Thiếu An trong fixture"));
    if (an.getDisplayName() != null) {
        throw new IllegalStateException("Tên của An phải null");
    }

    if (mapper.findVisibleByKey(7L, 103L).isPresent()
            || mapper.findVisibleByKey(7L, 999L).isPresent()
            || mapper.findVisibleByKey(9L, 101L).isPresent()) {
        throw new IllegalStateException("Sai hợp đồng không có dữ liệu");
    }
}
```

To test returning multiple objects, use a query intentionally having non-unique conditions in a test environment. Do not break the real table's primary key constraint to insert two rows with the same key and treat that as a normal fixture.

For integration tests, manage data and transactions clearly so each case starts from a known state. Mocking a Mapper to return an empty `Optional` only tests caller logic; it does not prove key-lookup SQL or MyBatis mapping is correct.

## 16. Common Design Mistakes

| Design Pattern | Problem | Contract-Based Fix |
| --- | --- | --- |
| Return `Customer` without caller handling null | Errors appear later when calling getters | Check for absence or use `Optional` consistently |
| Use primitive for a potentially missing result | Cannot represent null | Use wrapper/object or suitable absence-capable type |
| Select a nullable column to infer existence | Confuses null column with no row | Return a projection with a non-null key |
| Catch all `Exception` and return empty | Hides system errors as missing data | Separate execution errors from absent results |
| Add `LIMIT 1` to a key-incomplete query | Masks cardinality and scope bugs | Add full key parts or change query contract |
| Create empty object when no row exists | Loses absence information | Keep null/`Optional` or raise a clear business error |
| Omit tenant or soft-delete filter | Reads out-of-scope data | Express full conditions in SQL |
| `COUNT` then `SELECT` just to fetch an object | Extra query and still prone to races | Read directly under the 0–1 contract |

For aggregate queries like `COUNT` or `SUM`, "no source rows" has different semantics from entity key lookups. Do not apply entity-lookup null interpretation mechanically to every kind of SQL.

## 17. Reinforcement Exercises

### Exercise 1: Reading a Composite Key

A table has key `(tenant_id, id)`, and two tenants both have ID 101. Does a method returning a single `Customer` whose SQL only filters `id` satisfy the key-lookup contract?

**Hint:** no. Part of the key is missing; the return type cannot fix the SQL condition.

### Exercise 2: Understanding Empty Optional

In the visible Mapper, ID 103 has a physical row that is soft-deleted. Does an empty `Optional` mean the row does not exist anywhere in the table?

**Hint:** no. It only indicates no result satisfies all conditions of the visible query.

### Exercise 3: Distinguishing Nulls

How do lookups for `(7,102)` and `(7,999)` differ in the returned data?

**Hint:** the first case has a `Customer` object with a null name; the second case has no object inside `Optional`.

### Exercise 4: Handling Database Errors

Why should a lost connection not be converted to `Optional.empty` in a repository?

**Hint:** the system has not confirmed the data is absent—it failed to read the data. The two states lead to different business decisions and recovery policies.

### Exercise 5: Checking Existence Before Creating

Two threads both receive an empty `Optional` and then both insert the same business key. Does `Optional` guarantee only one thread can create it?

**Hint:** no. Unique constraints and concurrent-write handling strategies are needed; a read result is not a locking mechanism.

### Exercise 6: Re-Reading After Changes

One session reads and sees no row, another connection inserts and commits, and the old session reads again and still sees nothing. Which layers must be checked before modifying `WHERE`?

**Hint:** local cache, second-level cache if enabled, and transaction isolation/snapshot.

## 18. Principles to Keep

Key-lookup queries typically carry a 0–1 contract: use full keys, select needed columns, and express absence explicitly via null or `Optional`. If business rules require the data to exist, convert absence into an error at the layer responsible for deciding.

Distinguish no row, a row with a null column, and an unexecutable query. Verify with fixtures containing non-existent keys, out-of-scope keys, and null data so a single happy path does not hide critical bugs.