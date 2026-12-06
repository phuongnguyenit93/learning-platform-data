# Choosing Return Types for Single-Row and Multi-Row Queries

## 1. Return Type Is the Mapper's Contract

A Mapper method does more than name an SQL statement. Its return type also tells callers whether a query might find no data, might return multiple results, and how results should be processed.

In the **Mapper** chapter of the **MYBATIS** module, choosing a return type connects three decisions:

1. How many results business logic expects: exactly one, at most one, or many.
2. Whether SQL and database constraints guarantee that cardinality.
3. How MyBatis maps results into Java objects or collections.

MyBatis lets Java applications write SQL proactively and map parameters and results consistently. Because the application owns the SQL, declaring `Customer findByName(...)` does not make customer names unique in the database.

```mermaid
flowchart TD
    A[Query requirement] --> B{Expected result count by contract?}
    B -->|At most one| C[Object or Optional]
    B -->|Exactly one| D[Object or Optional with mandatory check]
    B -->|Many| E[List or suitable collection structure]
    E --> F{Usage pattern?}
    F -->|Normal sequential reading| G[List]
    F -->|Lookup by key| H[Map with MapKey]
    F -->|Incremental reading of large sets| I[Cursor with clear resource lifecycle]
```

## 2. Quick Selection Table

| Need | Usually Suitable Return Type | When No Results Exist | What Must Be Checked |
| --- | --- | --- | --- |
| Lookup by key, may not exist | `Customer` | `null` | Caller handles missing data |
| Lookup by key, make absence explicit | `Optional<Customer>` | `Optional.empty()` | Do not use Optional to hide duplicate results |
| Business requires existence | Object/Optional, then convert absence to business error | Error decided by business layer | SQL and keys must restrict result count properly |
| Find multiple customers | `List<Customer>` | Empty list in normal MyBatis flow | Ordering, size, and pagination needs |
| Fetch a single column across rows | `List<Long>`, `List<String>` | Empty list | `resultType` is the type of each value |
| Look up results by ID | `Map<Long, Customer>` with `@MapKey("id")` | Empty map in normal flow | Map key is genuinely unique |
| Read many results incrementally | `Cursor<Customer>` | No elements when iterating | Keep resources valid and always close cursor |
| Count rows | `long` or `Long` | `COUNT` normally returns `0` | Numeric type and aggregate SQL structure |
| Sum that may be NULL | `BigDecimal` or suitable absence representation | May be `null` | `SUM`, `COALESCE` semantics and business contract |

These behaviors apply to standard MyBatis 3 query Mappers with corresponding type support. Custom plugins, language drivers, or project wrapper layers may add custom behavior; do not infer external utilities solely from a Java type name.

## 3. Single-Result Queries: Object or Optional

### 3.1. Returning an Object

```java
Customer findById(@Param("id") long id);
```

In the standard single-result query path:

- No mapped object: returns `null`.
- One mapped object: returns that object.
- Multiple mapped objects: raises an error such as `TooManyResultsException`.

This declaration fits when project convention uses `null` to represent not found. Callers must check before invoking getters:

```java
Customer customer = mapper.findById(101L);
if (customer == null) {
    throw new IllegalStateException("Customer 101 not found");
}
```

MyBatis does not automatically know whether a missing customer is an error or a normal business outcome. That decision belongs to the orchestration layer using the Mapper.

### 3.2. Returning Optional

```java
Optional<Customer> findOptionalById(@Param("id") long id);
```

`Optional` makes the possibility of absence explicit in the method signature:

```java
Customer customer = mapper.findOptionalById(101L)
    .orElseThrow(() -> new IllegalStateException("Customer does not exist"));
```

No result produces `Optional.empty()`. One object produces an `Optional` containing that object.

`Optional<Customer>` is still an **at-most-one** contract. If SQL returns multiple objects, MyBatis does not pick one to put inside Optional. You must fix the SQL condition, data constraints, or switch the contract to a collection.

### 3.3. Exactly One Is Stronger Than At Most One

A primary key guarantees no two rows share the same ID, yet there can still be zero rows for a given ID. Thus, lookup by primary key usually has a 0–1 data contract, not automatically exactly one.

When business logic requires data to exist, convert the absence case into a meaningful error at the appropriate layer. Do not rely on a delayed `NullPointerException` to enforce a required-data rule.

## 4. Do Not Use the Return Type to Mask Wrong Cardinality

Suppose multiple customers can share the same name:

```java
Customer findByName(@Param("name") String name);
```

```xml
<select id="findByName" resultType="com.example.domain.Customer">
  SELECT id, email, display_name, active
  FROM customer
  WHERE display_name = #{name}
</select>
```

If two customers share a name, this signature conflicts with the data that can be returned. Reasonable fixes depending on requirements include:

- Returning `List<Customer>` if business logic wants all customers with that name.
- Querying by a genuinely unique key such as ID or an email with a unique constraint.
- If business logic truly needs only the first element according to a rule, writing SQL with deterministic ordering and row limiting.

For example, "customer with the smallest ID for that name," using limiting syntax supported by the DBMS:

```sql
SELECT id, email, display_name, active
FROM customer
WHERE display_name = ?
ORDER BY id
FETCH FIRST 1 ROW ONLY
```

This is a different contract from "find the unique customer by name." Do not add a one-row limit just to make duplicate-data errors disappear.

If selecting the first element by a column that may have ties, include a tie-breaker such as ID in `ORDER BY` so results are deterministic under the defined rule.

## 5. Multiple Results: List Is the Standard Choice

```java
List<Customer> findByActive(@Param("active") boolean active);
```

In the standard list query flow, finding no data returns an empty list. Callers can write:

```java
List<Customer> customers = mapper.findByActive(true);
if (customers.isEmpty()) {
    System.out.println("No active customers yet");
}
```

Do not wrap a list in `Optional<List<Customer>>` to represent zero elements. An empty list already carries that semantics; a combined wrapper is also not the default way to ask MyBatis for a multi-result query.

### 5.1. List Does Not Guarantee Business Order on Its Own

`List` preserves the order in which the query path returns elements, but if SQL lacks `ORDER BY`, that order should not be considered stable across executions.

```sql
SELECT id, email, display_name, active
FROM customer
WHERE active = ?
ORDER BY id
```

When business logic needs sorting, put the rule into SQL. Do not rely on observing rows once arriving in primary-key order by coincidence.

### 5.2. List Does Not Auto-Paginate

Declaring `List<Customer>` can materialize the entire result set in memory. If conditions could match millions of rows, add limits, pagination, or incremental processing.

MyBatis core does not automatically provide a `Page<Customer>` type with total counts just because a method is named `findPage`. A plugin or integration library can do so, but it must be configured and understood separately.

`RowBounds` also does not guarantee that the SQL itself is limited at the database layer. How data transfer and query cost are reduced depends on SQL, the driver, and plugins in use.

### 5.3. Select Only Needed Columns

If only IDs are needed for subsequent processing:

```java
List<Long> findIdsByActive(@Param("active") boolean active);
```

XML can select one column and use `resultType="java.lang.Long"`. There is no need to construct a Customer object holding only ID while leaving remaining attributes unset, unless the data contract truly requires that object shape.

## 6. End-to-End Example: One Mapper with Multiple Return Contracts

### 6.1. Sample Data

The example uses basic SQL compatible with H2 and many databases with corresponding BOOLEAN support:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    active BOOLEAN NOT NULL
);

INSERT INTO customer (id, email, display_name, active)
VALUES (101, 'lan@example.test', 'Lan Nguyễn', TRUE);

INSERT INTO customer (id, email, display_name, active)
VALUES (102, 'minh@example.test', 'Minh Trần', FALSE);

INSERT INTO customer (id, email, display_name, active)
VALUES (103, 'an@example.test', 'An Phạm', TRUE);
```

### 6.2. Result Object

```java
package com.example.domain;

public class Customer {
    private Long id;
    private String email;
    private String displayName;
    private Boolean active;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
    public Boolean getActive() { return active; }
    public void setActive(Boolean active) { this.active = active; }
}
```

### 6.3. Mapper Interface

```java
package com.example.persistence;

import java.util.List;
import java.util.Map;
import java.util.Optional;
import com.example.domain.Customer;
import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);

    Optional<Customer> findOptionalById(@Param("id") long id);

    List<Customer> findByActive(@Param("active") boolean active);

    List<Long> findIdsByActive(@Param("active") boolean active);

    long countByActive(@Param("active") boolean active);

    @MapKey("id")
    Map<Long, Customer> mapByActive(@Param("active") boolean active);

    Cursor<Customer> scanByActive(@Param("active") boolean active);
}
```

Both ID lookup methods are placed side by side to compare nullable object and Optional. In a real API, pick one consistent convention rather than keeping two equivalent methods differing only in result wrapping.

### 6.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="customerResult" type="com.example.domain.Customer">
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="displayName" column="display_name"/>
    <result property="active" column="active"/>
  </resultMap>

  <sql id="customerColumns">
    id, email, display_name, active
  </sql>

  <select id="findById" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE id = #{id}
  </select>

  <select id="findOptionalById" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE id = #{id}
  </select>

  <select id="findByActive" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>

  <select id="findIdsByActive" resultType="java.lang.Long">
    SELECT id
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>

  <select id="countByActive" resultType="java.lang.Long">
    SELECT COUNT(*)
    FROM customer
    WHERE active = #{active}
  </select>

  <select id="mapByActive" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>

  <select id="scanByActive" resultMap="customerResult" fetchSize="100">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>
</mapper>
```

Assume the XML is registered in the configuration and the factory is built with the right data source. These declarations define how each individual result is mapped; wrapping into object, Optional, List, Map, or Cursor also depends on the Mapper signature.

### 6.5. Verifying Several Results

```java
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    Customer lan = mapper.findById(101L);
    Optional<Customer> missing = mapper.findOptionalById(999L);
    List<Customer> active = mapper.findByActive(true);
    List<Long> ids = mapper.findIdsByActive(true);
    long count = mapper.countByActive(true);
    Map<Long, Customer> byId = mapper.mapByActive(true);

    if (lan == null || !"Lan Nguyễn".equals(lan.getDisplayName())) {
        throw new IllegalStateException("Incorrect result for lookup by ID");
    }
    if (missing.isPresent()) {
        throw new IllegalStateException("Non-existent ID must be absent");
    }
    if (active.size() != 2 || count != 2L) {
        throw new IllegalStateException("Incorrect active customer count");
    }
    if (!ids.equals(java.util.Arrays.asList(101L, 103L))) {
        throw new IllegalStateException("Incorrect ID list or order");
    }
    if (!byId.containsKey(101L) || !byId.containsKey(103L)) {
        throw new IllegalStateException("Incorrect result map keys");
    }
}
```

This snippet illustrates checking the example's contracts, not a claim that the program has been executed across all database systems. For a real project, place corresponding assertions in integration tests with clearly managed fixtures.

## 7. resultType in XML Is the Type of Each Element

A common mistake is writing:

```xml
<!-- Do not use this to describe a list of Customer. -->
<select id="findByActive" resultType="java.util.List">
  SELECT id, email, display_name, active
  FROM customer
  WHERE active = #{active}
</select>
```

In a query returning a list of Customer, `resultType` must describe the type of each mapped item, or use an appropriate `resultMap`:

```xml
<select id="findByActive" resultType="com.example.domain.Customer">
  SELECT id, email, display_name AS displayName, active
  FROM customer
  WHERE active = #{active}
  ORDER BY id
</select>
```

The Java method signature `List<Customer>` tells MyBatis that the caller wants multiple results. XML does not set `resultType` to List.

Similarly:

- `Optional<Customer>` still uses Customer mapping, not `resultType="java.util.Optional"`.
- `Cursor<Customer>` still maps each Customer.
- `Map<Long, Customer>` with MapKey still needs Customer value mapping, not changing `resultType` to Map just to match the outer container class.

When using `resultType` with auto-mapping, ensure column names/aliases match property names. Explicit `resultMap` is useful when you want clear control over names and types.

## 8. Two Different Meanings of Map

### 8.1. Map Representing the Columns of One Result

```java
Map<String, Object> findSummaryById(@Param("id") long id);
```

With XML `resultType="map"`, keys can be column labels and values the corresponding JDBC values. This represents **one row** as a map, provided no other declaration such as MapKey changes the handling path.

This approach is flexible but reduces Java type checking. Callers must know which keys exist and what value types actually appear. Label casing is also influenced by aliases, drivers, and the DBMS, so test in the actual environment.

Do not choose Map merely to avoid defining a DTO with a clear contract for stable data.

### 8.2. Map as an Index Over Multiple Objects

```java
@MapKey("id")
Map<Long, Customer> mapByActive(@Param("active") boolean active);
```

Here each value is a `Customer`; `id` is the property used as the key. This is not a map of column names.

Conditions to uphold:

- The key property must be mapped properly.
- The actual key type must match the declared generic type.
- Objects need unique keys unless overwriting results is intended.

If `@MapKey("active")` is used, multiple customers sharing the same status collide on the key. A single-value map per key does not group all customers into a list; elements can overwrite one another as they are inserted.

To group into `Map<Boolean, List<Customer>>`, typically fetch `List<Customer>` and group in Java, or design an explicit processing step. Do not assume MapKey automatically builds multi-level grouping structures from the method's generic signature.

`ORDER BY` in SQL also does not guarantee every returned Map preserves insertion order by default. If ordering is required, choose a structure and transformation step with explicit guarantees.

## 9. Cursor for Large Result Sets and Reading Lifecycle

`Cursor<Customer>` lets callers iterate through results incrementally via MyBatis's API. It is suitable when many results must be processed without building an entire `List` before starting work.

```java
try (SqlSession session = factory.openSession();
     Cursor<Customer> cursor = session
         .getMapper(CustomerMapper.class)
         .scanByActive(true)) {
    for (Customer customer : cursor) {
        process(customer);
    }
}
```

`process` represents application work. The enclosing method must handle or declare the resource-closing exception required by the `Cursor` API.

Resources are closed in reverse declaration order: cursor first, session second. Do not return a cursor from a helper that already closed its session for the caller to read outside the resource scope.

### Limitations to Understand

- A Cursor does not automatically guarantee the JDBC driver uses minimal memory in every configuration.
- `fetchSize` is a hint to the driver, not a guarantee of the query's result count limit.
- Processing too slowly can hold connections and transactions open for a long time.
- Reading additional lazy relations per item can still trigger N+1 queries.
- Boundaries must be chosen carefully when per-item processing has side effects or can fail midway.

Declaring `Stream<Customer>` is not the default way to ask core MyBatis for Cursor-like streaming. Do not assume streaming support solely because Java has a `Stream` interface.

## 10. ResultHandler Is Another Way to Process Multiple Results

When callback-based result processing is desired, MyBatis can use `ResultHandler` instead of returning a full List:

```java
void scanCustomers(ResultHandler<Customer> handler);
```

With XML declaring a `resultMap` for Customer, the application can pass a handler to process each result. A `ResultHandler` parameter controls execution, not a value placed into a WHERE clause.

This approach needs a clear contract for side effects, early termination, error handling, and session lifetime. With complex nested result mappings, you must also understand to what extent an object is assembled when the handler receives it.

For standard API list queries, `List` is usually simpler. Choose `Cursor` or `ResultHandler` when processing and resource management needs fit, not just because they sound more optimized.

## 11. Scalar Types, NULL Values, and Aggregate Queries

### 11.1. Primitives Fit Only When Results Cannot Be Absent or NULL

```java
int findAgeById(@Param("id") long id);
```

If no row exists or the mapped value is `null`, primitive `int` cannot represent that state. The Mapper may throw a binding error from returning null to a primitive type.

If data may be absent, consider `Integer` or a suitable absence contract. Avoid substituting `0` for missing data when `0` is also a valid business value.

MyBatis does not automatically infer that `OptionalInt`, `OptionalLong`, or other specialized optionals share the same Mapper support as `Optional<T>`. Choose a type actually supported by your version and mapping mechanism.

### 11.2. COUNT Can Often Use long

```java
long countByActive(@Param("active") boolean active);
```

`SELECT COUNT(*) FROM ... WHERE ...` without `GROUP BY` normally returns one row with value `0` when no source rows match. This is an appropriate case for a non-null type like `long` if data bounds fit.

Using `long` also avoids `int` limits on large tables. However, consider numeric bounds across DBMS, driver, and Java if dealing with exceptionally large datasets.

Adding `GROUP BY` or `HAVING` can change the returned row count. Do not apply "COUNT always returns exactly one row" to every SQL query containing COUNT.

### 11.3. SUM Can Return NULL Despite Having One Aggregate Row

```sql
SELECT SUM(amount)
FROM invoice
WHERE customer_id = ?
```

If no matching values exist, SQL can return one row whose sum is `NULL`. `BigDecimal` can represent this; `Optional<BigDecimal>`, if used, may become empty because the sum value is null, even though SQL returned an aggregate row.

If business logic defines an empty sum as zero, `COALESCE` can be used with an appropriate type:

```sql
SELECT COALESCE(SUM(amount), 0)
FROM invoice
WHERE customer_id = ?
```

That is a data-semantics choice, not merely a trick to avoid null. For money or exact numbers, choose `BigDecimal` and verify scale/precision instead of switching to `double` for convenience.

## 12. SQL Row Count and Root Object Count Can Differ

In a simple single-table query, one row typically corresponds to one result object. With joins and nested resultMaps, multiple SQL rows can collectively describe one root object holding child collections.

For instance, one order with three line items may produce three joined rows yet be assembled by MyBatis into a single Order containing three elements. Identifying `<id>` mappings and `resultMap` structure play an important role.

Therefore, when analyzing a single-object return contract, evaluate the number of root objects MyBatis produces after mapping, rather than just looking at raw ResultSet row counts.

Conversely, do not arbitrarily use `Set` or `DISTINCT` to hide an unintended row-multiplying join. Determine cardinality and result shape first, then design SQL and `resultMap` accordingly.

## 13. Arrays, Sets, and Specialized Structures

MyBatis can handle certain collection types and arrays in multi-result queries, such as `Customer[]` or `Set<Customer>`, depending on supported creation and conversion mechanisms.

However, `List` is usually the clearest choice for ordered query results. When picking another structure, weigh:

| Structure | What to Clarify |
| --- | --- |
| `Customer[]` | Does the caller genuinely need an array or just a variable-size list? |
| `Set<Customer>` | How do `equals`/`hashCode` define duplicates, and could needed data be lost? |
| Specifically ordered collections | Does the collection creation mechanism preserve the ordering contract? |
| Custom wrappers like `Page<Customer>` | Is a real plugin/converter actually configured? |

Do not pick `Set` just to make element counts look smaller after a flawed join query. A domain class that does not define equality by ID may also prevent `Set` from deduplicating as the caller assumes.

## 14. How to Verify Return Contracts

Using small, known fixture data, verify these cases:

1. **One existing result:** ID, name, and key attributes match expectations.
2. **No result:** object is null or empty Optional per chosen contract.
3. **Multiple results for single-object query:** error is surfaced rather than randomly picking one.
4. **Empty list:** caller handles it normally without assuming a first element always exists.
5. **Ordering:** List matches `ORDER BY`, including tie-breaker rules when sort values match.
6. **Map:** key count and key types match; duplicate-key cases are checked if data can repeat.
7. **NULL values:** primitives, wrappers, and Optional follow SQL semantics accurately.
8. **Cursor:** iterated and closed within a valid session scope, including error paths.

To test a multi-result error, use a query whose conditions can match multiple objects. Do not try inserting duplicate primary keys into a table expecting the error at the Mapper step; the database will reject it during data setup.

Integration checks should use a schema and driver close to the real environment when specialized types, pagination, or DBMS-specific SQL are involved. Mocking only proves a fake object was returned; it does not prove MyBatis mappings are right.

When using Spring Boot, choose the Mapper managed by the application configuration. With Cursor or lazy loading, keep appropriate transaction/session boundaries; return types do not extend resource lifetimes on their own.

## 15. Reinforcement Exercises

### Exercise 1: Choosing a Contract for Email

Email has a unique constraint, yet an input email might not be registered. Choose `Customer`, `Optional<Customer>`, or `List<Customer>`?

**Hint:** nullable object or Optional both express 0–1 per project convention. List is unnecessary when the contract already guarantees at most one; mandatory existence is checked in the business layer.

### Exercise 2: Evaluating Optional

Does changing a method returning `Customer` to `Optional<Customer>` fix a `TooManyResultsException`?

**Hint:** no. Optional expresses absence, not collapsing multiple objects into a single one.

### Exercise 3: Choosing resultType

If a method returns `List<Customer>`, should XML set `resultType` to List or Customer?

**Hint:** Customer is the type of each result item, or use a `resultMap` for Customer. The Mapper signature handles the collection wrapper.

### Exercise 4: Finding a MapKey Bug

A query returns three customers, two sharing the same name. Does `@MapKey("displayName")` guarantee the map holds all three customers?

**Hint:** no. Duplicate keys overwrite values. Use a unique key or fetch a List and group into lists by name.

### Exercise 5: COUNT and SUM

Why can a COUNT method conveniently return `long`, while SUM on monetary amounts usually requires considering `BigDecimal` and `null`?

**Hint:** ungrouped COUNT usually returns a single non-null value, even when zero. SUM can return null for an empty input set and needs an exact numeric type per business rules.

### Exercise 6: Cursor Escaping the Session

A helper opens a session inside try-with-resources and returns a `Cursor` to the caller. Why is having the Cursor signature insufficient to make this design right?

**Hint:** the session closes before the caller iterates. Cursor still needs valid execution resources; ownership and closing timing must be redesigned.

## 16. Selection Principles to Keep

Start from the result count allowed by business rules, then verify whether SQL and constraints enforce that contract. Object/Optional suits 0–1, List suits 0–n, while Map and Cursor serve specific usage patterns requiring extra conditions.

In XML, describe the type of each individual result using `resultType` or `resultMap`. In Java, pick clear container structures and absence-handling rules. Always test zero, one, many, and NULL cases rather than only testing the happy path.