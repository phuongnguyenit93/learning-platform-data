# Verifying Result Shapes When SQL or the Java Model Changes

A SQL query that still executes does not prove the Mapper still returns the right data after a change. Changing an alias can leave a property `null`; adding a join can multiply rows; changing `Long` to `long` can mask missing data; renaming a Java property can break the mapping contract without the compiler noticing.

This lesson belongs to the **Result Mapping** chapter of the **MYBATIS** module. With an explicit-SQL workflow, we must verify the SQL projection, `resultType` or `resultMap`, Mapper return type, and Java object semantics simultaneously. This lesson presents how to specify the result contract, choose test data, and detect both obvious failures and silent drift.

## 1. What Makes Up a Result Shape?

"Shape" is more than just the name of a Java class. For any query, evaluate these dimensions:

| Dimension to verify | Question |
| --- | --- |
| Column labels | Which labels does SQL return for MyBatis to map? |
| Data types | Which Java type does each value enter, and is the conversion valid? |
| Nullability | Which columns can lack a value in the actual projection? |
| Multiplicity | Is there one result, multiple results, or zero results? |
| Identity | What distinguishes two objects or merges multiple joined rows? |
| Structure | Is the result flat, nested objects, or child collections? |
| Ordering | Is an order guaranteed by SQL, along with tie-breaking criteria? |
| Semantics | Does the mapped value represent the exact domain quantity needed? |

For example, a `totalSpent` property typed as `BigDecimal` and non-null can still be wrong if SQL accidentally includes cancelled orders. Right data types alone do not prove right semantics.

## 2. The Contract Spans Multiple Layers

```text
Schema and data
        |
        v
Final SQL after dynamic evaluation
        |
        v
ResultSet: column labels, types, values, row count
        |
        v
TypeHandler + resultType/resultMap
        |
        v
Mapped object
        |
        v
Mapper return type: single object, List, Map, Cursor...
        |
        v
Business layer consuming the result
```

Each change must be evaluated at the right layer:

- Renaming a column in schema: SQL may need edits even if Java properties stay unchanged.
- Changing an alias: mapping may need edits even if SQL remains valid.
- Renaming a Java property: `resultMap`, aliases, or auto-mapping conventions may need updates.
- Adding a join: row counts and aggregated values may change.
- Changing Mapper return type: single-result vs. multi-result contract changes.
- Changing a `TypeHandler`: values may be interpreted differently even if column labels stay identical.

This is why compilation checks and a standalone SQL run cannot replace testing through the real Mapper.

## 3. Baseline Example: Customer Spend Report

Requirement: return one row per customer, including display name, number of paid orders, and total amount of those orders. Customers with no paid orders must still appear with zero count and zero total.

### 3.1. Schema and data distinguishing edge cases

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

INSERT INTO customer (id, display_name)
VALUES (101, 'Nguyễn Linh');

INSERT INTO customer (id, display_name)
VALUES (102, 'Trần An');

INSERT INTO customer (id, display_name)
VALUES (103, 'Lê Bình');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1001, 101, 100.00, 'PAID');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1002, 101, 50.00, 'PAID');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1003, 103, 0.00, 'PAID');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1004, 103, 500.00, 'CANCELLED');
```

This dataset intentionally includes:

- One customer with two paid orders.
- One customer with zero orders.
- One customer with one paid order of zero amount.
- One cancelled order that must not be summed into the report.

If you only create one customer with one order, many join or aggregation bugs stay hidden.

### 3.2. Java model

```java
package com.example.report;

import java.math.BigDecimal;

public class CustomerSpendView {
    private Long customerId;
    private String displayName;
    private Long orderCount;
    private BigDecimal totalSpent;

    public CustomerSpendView() {
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Long getOrderCount() {
        return orderCount;
    }

    public void setOrderCount(Long orderCount) {
        this.orderCount = orderCount;
    }

    public BigDecimal getTotalSpent() {
        return totalSpent;
    }

    public void setTotalSpent(BigDecimal totalSpent) {
        this.totalSpent = totalSpent;
    }
}
```

Using wrapper types for numeric properties lets tests spot unassigned values instead of mistaking primitive defaults for valid data. The report contract still requires them to be non-null.

### 3.3. Mapper and explicit mapping

```java
package com.example.report;

import java.util.List;

public interface CustomerReportMapper {
    List<CustomerSpendView> findSpendReport();
}
```

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.report.CustomerReportMapper">
    <resultMap id="customerSpendResult"
               type="com.example.report.CustomerSpendView"
               autoMapping="false">
        <id column="customer_id" property="customerId"/>
        <result column="display_name" property="displayName"/>
        <result column="order_count" property="orderCount"/>
        <result column="total_spent" property="totalSpent"/>
    </resultMap>

    <select id="findSpendReport"
            resultMap="customerSpendResult">
        SELECT c.id AS customer_id,
               c.display_name AS display_name,
               COUNT(o.id) AS order_count,
               COALESCE(SUM(o.total_amount), 0) AS total_spent
        FROM customer c
        LEFT JOIN purchase_order o
          ON o.customer_id = c.id
         AND o.status = 'PAID'
        GROUP BY c.id, c.display_name
        ORDER BY c.id
    </select>
</mapper>
```

`autoMapping="false"` makes the example contract easy to read: only declared mappings are used. This does not prove all required columns exist in the projection; tests must still verify values.

### 3.4. Write down the contract before making edits

| Property | SQL label | Requirement |
| --- | --- | --- |
| `customerId` | `customer_id` | Non-null, unique in the list |
| `displayName` | `display_name` | Exact customer name, non-null per current data |
| `orderCount` | `order_count` | Number of `PAID` orders; zero when no matching orders |
| `totalSpent` | `total_spent` | Sum of `PAID` order amounts; zero when nothing to sum |

The outer list must have three elements ordered by ID in the sample data. Despite both having zero total spend, customer `102` has `orderCount = 0`, whereas customer `103` has `orderCount = 1`.

## 4. Testing the Mapper with Values That Distinguish Bugs

JUnit assertions can be written as follows, assuming fixtures are loaded and `mapper` is the real Mapper:

```java
List<CustomerSpendView> rows = mapper.findSpendReport();

assertEquals(3, rows.size());
assertEquals(
    List.of(101L, 102L, 103L),
    rows.stream()
        .map(CustomerSpendView::getCustomerId)
        .toList()
);

Map<Long, CustomerSpendView> byId = rows.stream()
    .collect(Collectors.toMap(
        CustomerSpendView::getCustomerId,
        Function.identity()
    ));

CustomerSpendView linh = byId.get(101L);
assertNotNull(linh);
assertEquals("Nguyễn Linh", linh.getDisplayName());
assertEquals(Long.valueOf(2L), linh.getOrderCount());
assertNotNull(linh.getTotalSpent());
assertEquals(0, new BigDecimal("150.00").compareTo(linh.getTotalSpent()));

CustomerSpendView an = byId.get(102L);
assertNotNull(an);
assertEquals(Long.valueOf(0L), an.getOrderCount());
assertNotNull(an.getTotalSpent());
assertEquals(0, BigDecimal.ZERO.compareTo(an.getTotalSpent()));

CustomerSpendView binh = byId.get(103L);
assertNotNull(binh);
assertEquals(Long.valueOf(1L), binh.getOrderCount());
assertNotNull(binh.getTotalSpent());
assertEquals(0, BigDecimal.ZERO.compareTo(binh.getTotalSpent()));
```

The check uses `java.util`, `java.util.stream.Collectors`, `java.util.function.Function`, `BigDecimal`, and JUnit assertions. `Stream.toList()` requires supporting Java versions; on older versions collect with `Collectors.toList()`.

The assertions target specific failures:

- List size catches dropped or duplicated customers.
- ID list catches ordering bugs when order is part of the contract.
- `Collectors.toMap` without a merge function exposes unintended duplicate IDs.
- Display name catches alias or property drift.
- Order count and total spend catch join, filter, and aggregation logic bugs.
- `compareTo` verifies monetary value without depending on scale differences unrelated to this contract.

Do not check only `rows != null`. That says almost nothing about whether columns mapped properly.

## 5. When SQL Changes Aliases or Column Lists

### 5.1. Changing a label while forgetting to update mapping

Suppose you change:

```sql
c.display_name AS display_name
```

to:

```sql
c.display_name AS customer_name
```

yet keep:

```xml
<result column="display_name" property="displayName"/>
```

SQL may still run. However, the label expected by the mapping is gone from the projection. The `displayName` property may no longer be populated as before.

Pick one intentional direction:

- Keep the old label to preserve the mapping contract.
- Update the mapping and related tests to match the new label.

Do not conclude that because the real column name in the table did not change, aliases do not affect MyBatis. Mapping normally operates on column labels returned by the query via JDBC.

### 5.2. Removing a column from the projection

Deleting `order_count` in SQL does not automatically remove `orderCount` from Java. Depending on the mapping path, the property may stay `null` or default rather than immediately raising an obvious error.

If the column is no longer part of the contract, update the target type and callers explicitly. If the column is still needed, mandatory value tests must catch its disappearance.

### 5.3. Adding a column

Adding a column may not affect an explicit `resultMap` with auto-mapping disabled. Yet under auto-mapping or `Map` results, the new column can show up as new Java data or trigger unknown-column warnings.

This is one reason to use explicit projections instead of `SELECT *` in Mappers with stable contracts.

## 6. When Changing a JavaBean, Constructor, or Property Type

### 6.1. Renaming a property

If `displayName` is renamed to `name`, the following mapping does not automatically update with a Java refactor:

```xml
property="displayName"
```

Refactoring tools may miss the full relationship across XML, annotations, SQL aliases, and the Java model. Check the corresponding statement and run Mapper tests.

With auto-mapping, renaming Java properties can also break the convention between `display_name` and `displayName`. Enabling `mapUnderscoreToCamelCase` does not make `display_name` automatically match any synonym.

### 6.2. Changing data types

Changes such as:

```text
Long -> Integer
BigDecimal -> double
String -> enum
LocalDateTime -> another temporal type
```

can all alter value ranges, precision, or how data is interpreted.

A few small test values can make `Long -> Integer` look safe even when real data exceeds limits. Simple monetary amounts may fail to expose precision issues when changing `BigDecimal` to binary floating-point.

Add meaningful boundary data and verify against actual column types. When using enums with codes stored in the database, configure an appropriate `TypeHandler`; do not assume a code like `P` automatically matches an enum constant named `PAID`.

### 6.3. Changing a wrapper to a primitive

Changing `Long orderCount` to `long orderCount` removes the ability to represent an unassigned state. A mapping bug can be masked by the default `0`.

Test data where the result must be non-zero. In the baseline example, customer `101` must have `orderCount = 2`; testing only customers with zero orders will fail to catch a bug that leaves the field permanently zero.

### 6.4. Switching to immutable types or records

When removing setters and moving to constructors, check how MyBatis picks constructors and passes arguments. Column order, argument types, argument names, or explicit constructor mappings can become critical parts of the contract.

Do not assume leaving SQL unchanged guarantees a Java class with a completely different initialization mechanism still receives data properly.

## 7. When Changing Joins, Aggregations, or Result Multiplicity

### 7.1. Moving a condition from `ON` to `WHERE`

The baseline query places the paid-order condition in `ON`:

```sql
LEFT JOIN purchase_order o
  ON o.customer_id = c.id
 AND o.status = 'PAID'
```

If edited to:

```sql
LEFT JOIN purchase_order o
  ON o.customer_id = c.id
WHERE o.status = 'PAID'
```

then rows without matching orders have `NULL` for order columns and fail the `WHERE` predicate. Customers without matching orders disappear from the report.

Mapping throws no error because remaining rows still have all expected columns and types. Tests must include a customer with zero orders to catch this semantic regression.

### 7.2. Changing `COUNT(o.id)` to `COUNT(*)`

With `LEFT JOIN`, a customer with no orders still produces a customer-side row. `COUNT(*)` counts that row instead of counting actual existing order IDs.

The case where customer `102` must have `orderCount = 0` catches this bug. Having the same `order_count` label and `Long` type does not mean the quantity is still right.

### 7.3. Adding another one-to-many join

A customer having multiple orders and multiple tags can multiply rows when joined together. Totals or counts can inflate while the JavaBean still maps cleanly.

Do not mechanically add `DISTINCT` to hide the issue. Determine the unit of aggregation, where aggregation occurs, and table relationships. For example, `SUM(DISTINCT amount)` can give wrong totals when two distinct orders share the same amount.

### 7.4. Changing single-object vs. multi-object contract

`resultType` describes one result's type; the Mapper return type governs receiving one vs. multiple results.

```java
CustomerSpendView findOneReport();
List<CustomerSpendView> findSpendReport();
```

A method returning one object does not limit the SQL query. If the result count grows, core MyBatis throws `TooManyResultsException` rather than picking the first row automatically.

## 8. When Changing Nested Structures

With `association` or `collection`, tests must also verify root object count, child element counts, and the links between them.

Example requirement:

```text
Customer A
├── Order 1
└── Order 2

Customer B
└── No orders
```

Check:

- There is only one root object for A.
- A's order list has exactly two elements with the right IDs.
- B still appears when required by the contract.
- No dummy order containing only `null` properties is created.
- Rows with identical or different IDs are merged properly by identity.

Changing the alias of an ID column in a nested `resultMap` can affect how MyBatis identifies and merges objects, not just drop a display value.

When adding pagination, verify that limits apply to the right domain unit. Limiting joined rows directly can slice a child collection in half or produce a page with fewer root objects than expected. A design typically needs to select the root object set first before fetching required relationships.

## 9. `Map`, `@MapKey`, and Ordering Also Need Contracts

### 9.1. Single-row `Map`

With `Map<String, Object>`, changing an alias can change the key callers read. Code like `row.get("display_name")` receives no compile-time key checking.

Tests should verify both present keys and values. With nullable columns, `get` returning `null` does not distinguish an absent key from a key with a `null` value; check `containsKey` if key presence is part of the contract.

### 9.2. Multi-object indexed `Map`

With:

```java
@MapKey("customerId")
Map<Long, CustomerSpendView> indexReport();
```

the `customerId` property must still exist and each key must suit indexing. If SQL changes cause multiple results to share a key, a normal Map does not hold multiple independent values for that key; values may overwrite each other.

Verify the key count and key-to-object pairing, not just that the Map is non-empty.

### 9.3. Ordering

Without `ORDER BY`, one run returning ascending IDs is no guarantee for future runs.

If changing sort order to descending total spend, add a tie-breaker if business logic requires deterministic results:

```sql
ORDER BY total_spent DESC, customer_id ASC
```

An ordering test needs data with ties on the primary criterion. Data where all values differ cannot verify tie-breaking behavior.

## 10. Dynamic SQL: Test Branches Producing Actual Projections

A Mapper may have more than one final SQL statement. `<if>`, `<choose>`, `<foreach>`, and filter parameters produce multiple branches.

Branches worth testing include:

- No optional filters.
- Filters with normal values.
- Boolean `false` or numeric `0` still treated as valid inputs.
- Nullable parameters per contract.
- Empty, single-element, and multi-element input lists.
- A branch adding a table join or altering an aggregate expression.

Keep a DTO's projection stable across branches whenever possible. If one branch returns `order_count` while another omits it yet uses the same DTO, default properties can mask the missing contract piece.

There is no need to test meaningless combinations. Select branches that actually alter predicates, joins, projections, or nullability.

## 11. What Diagnostic Settings Can and Cannot Do

An auto-mapping-related setting is:

```xml
<setting name="autoMappingUnknownColumnBehavior" value="FAILING"/>
```

It can expose unmappable columns or properties during auto-mapping. Values include `NONE`, `WARNING`, and `FAILING`.

However, this setting does not prove:

- All required properties appear in the projection.
- Aggregated values have the right business meaning.
- Row counts match the contract.
- Child relationships have all elements.
- Ordering is deterministic.

Nor does it replace testing for a `resultMap` that explicitly disables auto-mapping like the baseline example.

Similarly, `mapUnderscoreToCamelCase` helps with naming conventions yet does not understand renaming `displayName` to `name`. `callSettersOnNulls` controls null assignment, not detecting all dropped columns. Understand which aspect a setting guards instead of treating a strict mode as a guarantee for the whole result.

## 12. Inspecting Metadata When Projection Verification Is Needed

In sensitive changes, you can check actual column labels returned by JDBC. Fetch the SQL from the active statement instead of copying a separate SQL string into the test and letting the two diverge.

For the baseline parameterless statement:

```java
MappedStatement statement = sqlSessionFactory
    .getConfiguration()
    .getMappedStatement(
        "com.example.report.CustomerReportMapper.findSpendReport"
    );

String sql = statement.getBoundSql(null).getSql();

try (Connection connection = dataSource.getConnection();
     PreparedStatement query = connection.prepareStatement(sql);
     ResultSet resultSet = query.executeQuery()) {

    ResultSetMetaData metadata = resultSet.getMetaData();
    List<String> labels = new ArrayList<>();

    for (int column = 1; column <= metadata.getColumnCount(); column++) {
        labels.add(
            metadata.getColumnLabel(column).toLowerCase(Locale.ROOT)
        );
    }

    assertEquals(4, labels.size());
    assertEquals(
        Set.of("customer_id", "display_name", "order_count", "total_spent"),
        new HashSet<>(labels)
    );
}
```

This snippet requires JDBC classes, collections, `MappedStatement`, and test assertions. It assumes `dataSource` is the source actually used by the factory and the statement has no `?` placeholders to bind.

For parameterized statements, do not just grab the raw SQL string and skip parameter mapping. Use an execution path that binds parameters properly or an appropriate inspection tool so you do not test a statement different from what the application runs.

Metadata can show JDBC names and types, yet different aggregate expressions or drivers may report different type and nullability details. Do not treat a driver-specific type name as a portable assertion across all engines unless that is the contract being enforced.

Metadata checks supplement value checks; they do not replace them. A properly labeled `total_spent` column can still hold a miscalculated sum.

## 13. Choosing the Right Test Scope and Environment

There are three distinct layers of evidence:

| Verification method | What it proves | Limitations |
| --- | --- | --- |
| Compilation and static checks | Java types and calls are valid within compiler visibility | Does not prove JDBC data matches XML |
| Tests with mocked Mapper | Business code handles mocked results as expected | Does not execute real SQL or real mapping |
| Mapper integration tests | SQL, JDBC, and MyBatis produce actual results | Needs representative data and environment |

In-memory databases help provide fast feedback, yet do not by default fully represent the production database engine. Types of SQL expressions, booleans, temporal types, alias casing, and dialect syntax can differ.

When changes touch these areas, run tests against the target database engine with the matching driver. Record versions and impactful configurations rather than just noting "worked on my machine."

If the application has multiple DataSources, ensure you test the right Mapper and the right `SqlSessionFactory`. One factory with snake-case conversion enabled does not speak for another factory without it.

## 14. A Practical Workflow for Everyday Changes

### Step 1: Write down the contract to preserve briefly

State element type, outer collection, required columns, nullability, multiplicity, and value semantics. For the baseline report: one row per customer, sum only `PAID` orders, keep customers without orders.

### Step 2: Identify affected layers

Did aliases, schema, JavaBeans, constructors, `TypeHandler`s, joins, or return types change? Locate and update declarations directly tied to that change.

### Step 3: Pick fixtures capable of exposing bugs

One-to-many, missing child relationships, `NULL`, zeros, ties in sorting, and records excluded by filters are high-value test scenarios.

### Step 4: Run the real statement through the Mapper

Verify data and shape, not only lack of exceptions. If the issue involves drivers or projections, add targeted JDBC checks.

### Step 5: Verify the contract at call sites

If `totalSpent` semantics changed, check downstream calculations. If an API DTO type changed, the JSON contract or API documentation is a separate layer to manage within the change's scope.

### Step 6: Keep tests that protect semantics

There is no need to repeat the same check for identical rows. Keep test cases that distinguish bugs SQL or model edits could introduce.

## 15. Tests That Easily Create a False Sense of Security

| Weak test | Why it is insufficient | How to increase value |
| --- | --- | --- |
| Checking only that the list is non-null | Confirms neither fields nor counts | Assert IDs, element counts, and representative values |
| Only one row of data | Misses duplication, wrong merging, or ordering | Include one-to-many and multiple root objects |
| Only non-`NULL` values | Misses lost nullability | Add nullable data and `LEFT JOIN` without child rows |
| All totals are non-zero | Does not test empty contract and literal zero | Include zero-row and zero-amount cases |
| Expectations generated from the same SQL under test | May copy the exact same bug | Compute expectations from small fixtures and business rules |
| Huge full-object snapshots | Hard to spot meaningful changes | Assert critical values and relationships |
| Running only with mocks | Never touches JDBC or mapping | Add integration tests for relevant statements |

A test with a few focused assertions is usually far more valuable than a giant snapshot that nobody can evaluate when a change fails.

## 16. Practice Exercises

Use the spend report example and test the following changes one by one, identifying what part of the contract is impacted each time:

1. Change alias `display_name` to `customer_name` without updating `resultMap`.
2. Change `COUNT(o.id)` to `COUNT(*)`.
3. Move `o.status = 'PAID'` from `ON` down to `WHERE`.
4. Rename Java `displayName` to `name` and update mapping intentionally.
5. Change sorting to descending total spend, adding a tie-breaker and tie test data.
6. Add a DTO reading only part of the projection, clearly defining which columns remain in the contract.

For each change, name a test that would fail if the contract broke and explain why. You pass the exercise when you can catch both "SQL fails to run" errors and "SQL runs yet returns semantically wrong results" errors.

## 17. Key Takeaways

- Result shape encompasses column labels, types, `NULL`, multiplicity, identity, structure, and ordering.
- Valid SQL does not guarantee mappings are still right; compiling Java also does not mean XML was updated.
- Real Mapper tests need data distinguishing one-to-many, absent data, zero values, and excluded rows.
- Diagnostic settings guard only part of the mechanism, not the entire contract.
- When changing joins or aggregations, verify numeric semantics alongside object shape.
- For engine-specific types and behavior, verify against a database and driver representative of production.
- Keep tests that express the contract clearly enough for readers to trace from fixtures and business requirements.