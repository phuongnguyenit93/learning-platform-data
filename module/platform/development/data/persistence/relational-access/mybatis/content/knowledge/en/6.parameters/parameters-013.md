# Verifying Parameter Names, Order, and Types in Executed SQL

## 1. Objectives and Scope

In the **Parameters** chapter of the **MYBATIS** module, a statement executing without errors does not prove inputs were passed properly. Two values of the same type can end up swapped; a filter can disappear inside dynamic SQL; a date/time value can be converted differently from business intent.

MyBatis lets you write SQL directly and map Java parameters over JDBC. To verify this mechanism, trace three contracts:

1. **Name:** which value from the input does the parameter expression select?
2. **Order:** which JDBC position in the final SQL receives that value?
3. **Type:** which type do the `TypeHandler` and JDBC driver use to handle that value?

This lesson guides you through cross-checking the Mapper signature, dynamic SQL, `BoundSql`, JDBC observations, and result data. It also lays the groundwork for testing queries involving `TypeHandler`s, transactions, caching, batching, or Spring Boot integration.

The primary scope is statements with `IN` parameters and `PreparedStatement` in MyBatis 3. Stored procedures with `OUT`/`INOUT` require additionally checking parameter modes and registration.

## 2. Verifying Across Multiple Layers of Evidence

```text
Mapper signature and call arguments
    -> Parameter access names
    -> Dynamic SQL producing BoundSql
    -> Ordered list of ParameterMappings
    -> Values/types bound via JDBC
    -> Database executes against real schema
    -> Results or data changes verified
```

Each layer answers a distinct question:

| Layer | What Can Be Confirmed | What Cannot Be Concluded from This Layer Alone |
| --- | --- | --- |
| Signature and `@Param` | Naming contract declared by the Mapper | That XML used the right names and SQL ran properly |
| `BoundSql` | Final SQL, mapping order, and configured type info | That the driver actually received the right values |
| JDBC observation | Positions and how parameters were set on the execution path | That filter semantics fit business rules |
| Data testing | Correct results and effects on representative cases | That all input combinations or all database engines work |

Do not treat a single log line as the sole proof for this entire chain.

## 3. End-to-End Example: Filtering Orders

Suppose the `purchase_order` table has:

```text
id             BIGINT
 tenant_id     BIGINT
 status        VARCHAR
 total_amount  DECIMAL
 created_at    TIMESTAMP
```

`id` is the order identifier. Timestamps in this example are without time zone and follow a consistent application convention before querying.

### 3.1. Mapper Interface

```java
package example.persistence;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<Map<String, Object>> search(
        @Param("status") String status,
        @Param("tenantId") Long tenantId,
        @Param("minimumTotal") BigDecimal minimumTotal,
        @Param("fromTime") LocalDateTime fromTime
    );
}
```

The Java parameter order is `status`, `tenantId`, `minimumTotal`, `fromTime`. Because each argument has `@Param`, SQL can reference them by name instead of forcing readers to track declaration positions.

### 3.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.OrderSearchMapper">
    <select id="search" resultType="map">
        SELECT id, tenant_id, status, total_amount, created_at
        FROM purchase_order
        WHERE tenant_id = #{tenantId,
                            javaType=java.lang.Long,
                            jdbcType=BIGINT}

        <if test="status != null and status.length() &gt; 0">
            AND status = #{status,
                           javaType=java.lang.String,
                           jdbcType=VARCHAR}
        </if>

        <if test="minimumTotal != null">
            AND total_amount &gt;= #{minimumTotal,
                                   javaType=java.math.BigDecimal,
                                   jdbcType=DECIMAL}
        </if>

        <if test="fromTime != null">
            AND created_at &gt;= #{fromTime,
                                 javaType=java.time.LocalDateTime,
                                 jdbcType=TIMESTAMP}
        </if>

        ORDER BY id
    </select>
</mapper>
```

Types are stated explicitly for easy cross-reference in this lesson. A project may let MyBatis infer them when context is clear, though during diagnostics you must know where the effective type info comes from.

`resultType="map"` only shapes each output row. It does not affect how `@Param` names input parameters. When checking keys in result maps, pay attention to column labels returned by the driver; the test examples below focus on business ID sets rather than assuming every driver uses identical key casing.

Running this query requires a `DataSource`, a JDBC driver supporting the example's types, the schema, and properly loaded Mapper/XML. `tenantId` is a required input and must be validated by the application against an authorized context.

## 4. Verify Names Before Verifying Positions

Illustrative call:

```java
mapper.search(
    "PAID",
    42L,
    new BigDecimal("100.00"),
    LocalDateTime.of(2026, 1, 1, 0, 0)
);
```

Name contract:

| Name Used in SQL | Expected Value | Java Source |
| --- | --- | --- |
| `tenantId` | `Long` `42` | Second argument |
| `status` | `String` `"PAID"` | First argument |
| `minimumTotal` | `BigDecimal` `100.00` | Third argument |
| `fromTime` | `LocalDateTime` start of `2026-01-01` | Fourth argument |

If XML writes `#{tenant}` instead of `#{tenantId}`, the issue to investigate is parameter naming. Reordering Java arguments or changing `resultMap` will not fix a missing parameter name.

For a direct DTO, parameter names are typically property paths. For a DTO with `@Param("query")`, paths may look like `query.tenantId`. For a `Map`, matching keys are required. Do not apply a single path convention across every input shape.

A direct scalar with an appropriate handler is a special case that can bind the source value itself without reading a property named after the placeholder. Thus, a placeholder name happening to work with a scalar does not prove that name will keep working when switching to a DTO or multiple arguments.

## 5. Bind Order Is Determined by the Final SQL

With all four filters present, the conceptual generated SQL is:

```sql
SELECT id, tenant_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = ?
  AND status = ?
  AND total_amount >= ?
  AND created_at >= ?
ORDER BY id
```

Expected bind table:

| JDBC Index | Mapping Property | Value | Java Type | Declared JDBC Type |
| --- | --- | --- | --- | --- |
| 1 | `tenantId` | `42` | `Long` | `BIGINT` |
| 2 | `status` | `PAID` | `String` | `VARCHAR` |
| 3 | `minimumTotal` | `100.00` | `BigDecimal` | `DECIMAL` |
| 4 | `fromTime` | `2026-01-01T00:00` | `LocalDateTime` | `TIMESTAMP` |

JDBC indices are 1-based. MyBatis fetches values per mapping and binds them in the order placeholders appear in SQL—not by taking Java arguments in order regardless of name.

Thus, the second Java argument `tenantId` is still bound at the first SQL position in this example.

### 5.1. Dynamic SQL Changes the Order

If `status` is `null` while `minimumTotal` and `fromTime` have values:

```sql
WHERE tenant_id = ?
  AND total_amount >= ?
  AND created_at >= ?
```

the expected mapping list is:

```text
1 -> tenantId
2 -> minimumTotal
3 -> fromTime
```

There is no empty placeholder reserved for `status`. When a branch disappears from the final SQL, its mapping is gone from the list as well.

### 5.2. One Value Can Appear Multiple Times

If `#{tenantId}` appears in two places in a statement, two JDBC positions must be set even though there is only one input value by that name.

Consequently, the number of mappings does not have to equal the number of Mapper method arguments.

Do not count `?` characters by scanning the SQL string and treat that as complete verification. Question marks can appear inside literals, comments, or database-specific operators. For a MyBatis statement, `getParameterMappings()` is far better structural evidence for binding placeholders.

## 6. Inspecting BoundSql to Verify Structure

`BoundSql` describes the SQL after evaluating dynamic content for a specific parameter object, along with mapping metadata and related additional parameters.

You can inspect it with:

```java
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;

String statementId = "example.persistence.OrderSearchMapper.search";

Map<String, Object> parameters = new HashMap<>();
parameters.put("status", "PAID");
parameters.put("tenantId", 42L);
parameters.put("minimumTotal", new BigDecimal("100.00"));
parameters.put("fromTime", LocalDateTime.of(2026, 1, 1, 0, 0));

MappedStatement statement = factory.getConfiguration()
    .getMappedStatement(statementId);

BoundSql boundSql = statement.getBoundSql(parameters);

System.out.println(boundSql.getSql());

int jdbcIndex = 1;
for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    Class<?> javaType = mapping.getJavaType();
    Object handler = mapping.getTypeHandler();

    System.out.printf(
        "%d | property=%s | javaType=%s | jdbcType=%s | handler=%s%n",
        jdbcIndex++,
        mapping.getProperty(),
        javaType == null ? "unknown" : javaType.getName(),
        mapping.getJdbcType(),
        handler == null ? "unknown" : handler.getClass().getName()
    );
}
```

This assumes `factory` is already built and the statement is loaded. Sample values are created separately for structural inspection.

The `Map` here supplies the names XML expects. It does not prove the Mapper proxy resolves method arguments properly, because this snippet never invokes the real Mapper method and may lack extra aliases the proxy generates. Pair it with an actual Mapper call in integration tests.

Calling `getBoundSql` evaluates SQL structure for the supplied input; it does not send the query over JDBC and does not prove the schema exists.

### 6.1. What to Cross-Check

With all filters active:

```text
tenantId, status, minimumTotal, fromTime
```

With `status` omitted:

```text
tenantId, minimumTotal, fromTime
```

Also cross-check Java type, declared JDBC type, and handler class. When types are inferred, you may see generic metadata like `Object` or a runtime-resolving handler. Do not assume generic metadata automatically means the wrong value was bound.

### 6.2. Do Not Build a Naive Value Resolver

Doing:

```java
parameters.get(mapping.getProperty());
```

only works for simple flat `Map`s. It is not a general-purpose resolver for all MyBatis parameters.

Other cases include:

- Property paths like `query.minimumTotal`.
- Direct scalars with their own handlers.
- Values created by `<bind>`.
- Additional parameters created for `<foreach>`.
- Named parameter structures constructed by the Mapper.
- Value storage details in mappings that vary with how SQL is built and MyBatis versions.

When building diagnostic tools, follow the resolution path of your MyBatis version or observe at the JDBC boundary. Do not print an inaccurate table of values and blame MyBatis for bad binding.

## 7. Observing JDBC and Reading Logs Properly

MyBatis logs commonly show lines like:

```text
Preparing: ... WHERE tenant_id = ? AND status = ? ...
Parameters: 42(Long), PAID(String), ...
```

Exact formatting depends on logging setup and integration. `Preparing` shows the SQL, and `Parameters` shows values in observed order.

For prepared statements, MyBatis does not usually splice all literals into a single SQL string to send to the database as a display log might show. SQL and parameter values are transmitted separately via JDBC.

A `DataSource` proxy tool can reconstruct an inline string for diagnostics. That string is an observability aid; it does not replace the binding contract or driver semantics.

### 7.1. When You Need to Inspect Setter Calls

For deeper verification, test-environment observers or JDBC wrappers can confirm:

```text
Position 1 -> Long value assignment
Position 2 -> String value assignment
Position 3 -> BigDecimal assignment
Position 4 -> date/time operation per matching handler and driver
```

Do not assume every date/time type maps to a single fixed setter across all engines. A handler may use `setObject` with a `java.time` object or another suitable mechanism depending on type and version.

When unit testing a custom handler, you can verify the exact setter that handler is designed to call. In multi-driver integration tests, prioritize conversion outcomes matching the data contract rather than assuming all drivers share one implementation path.

### 7.2. Observe Only Necessary Data

This lesson uses synthetic inputs so values can be read directly. With real data, log only permitted fields and mask sensitive values per project policy rather than dumping entire parameter objects.

The goal of diagnostics is linking names, positions, types, and representative values; logging does not need to duplicate entire business payloads.

## 8. Java Type, JDBC Type, and Column Type Are Three Distinct Layers

| Layer | Example | Question to Answer |
| --- | --- | --- |
| Java type | `BigDecimal` | What is the actual class of the input object? |
| JDBC type | `DECIMAL` | How do mapping and driver exchange the value? |
| Column type | `DECIMAL` with specific precision/scale | How does the database store and compare values? |

Declarations inside `#{...}` do not alter schema. `jdbcType=DECIMAL` will not fix a column storing strings, nor does it pick a business currency scale.

### 8.1. Integers

If IDs are `BIGINT` and the Java model uses `Long`, verify values are not inadvertently turned into `Integer` or numeric strings. Small sample values can hide type-range bugs; pick representative test values large enough to expose differences your project cares about.

### 8.2. Decimals

Initializing samples with:

```java
new BigDecimal("100.00")
```

preserves the exact intended decimal value. Do not pass through intermediate `double` values and blame MyBatis for decimal rounding artifacts.

Align precision, scale, rounding, and currency units. A threshold of `100.00` in one SQL query makes no sense if rows mix currencies without conversion or filtering.

### 8.3. Date and Time

`LocalDateTime` carries no time zone. Binding it to `TIMESTAMP` fits this example's agreed local-time convention, but does not express a global instant with time zone.

When a system uses `Instant`, time-zone-aware columns, or UTC conventions, verify column types, handlers, drivers, and sub-second precision. Testing only whole-second timestamps can miss fractional-second truncation.

### 8.4. Enums and Custom Types

An enum can be stored by name, ordinal, or business code. Seeing an enum name in logs does not prove the database received the intended storage code.

Inspect both the selected handler and raw column contents when a custom code is required. If both write and read paths share a broken but symmetric rule, a simple round-trip test alone can miss the storage-format bug.

## 9. NULL, Missing Parameter, and Omitted Branch Are Three Separate Cases

### 9.1. Parameter Name Does Not Exist

If SQL asks for `tenantId` while the input structure lacks that name, parameter resolution raises an error. This is not the same as a key existing with a `null` value.

### 9.2. Null Value Is Bound

When a placeholder remains in SQL and its value is `null`, check the JDBC type used for the corresponding `setNull` branch. MyBatis uses `jdbcTypeForNull` as a global fallback, though drivers may need a specific type for a given column.

Local declarations like `jdbcType=VARCHAR` clarify the contract for nullable parameters. They do not turn `column = NULL` into `column IS NULL`.

### 9.3. Dynamic SQL Branch Does Not Appear

In the example, a `null` `status` causes the status clause to be omitted. There is no SQL `NULL` binding for `status` on that call; its mapping simply does not appear in the final SQL.

If the requirement is finding orders with a `NULL` status, write a different SQL branch with `IS NULL`. If `status` is required, validate input instead of silently dropping the predicate.

When `@Param` is used, `_parameter != null` is not enough to check whether each value inside is non-null. Check the exact parameter name or path.

## 10. Test Data Must Expose Misbinding

Suppose we create a dataset:

| ID | `tenant_id` | `status` | `total_amount` | `created_at` |
| --- | --- | --- | --- | --- |
| 101 | 42 | PAID | 150.00 | 2026-01-10 09:00:00 |
| 102 | 42 | NEW | 200.00 | 2026-01-10 09:00:00 |
| 103 | 7 | PAID | 200.00 | 2026-01-10 09:00:00 |
| 104 | 42 | PAID | 50.00 | 2026-01-10 09:00:00 |
| 105 | 42 | PAID | 150.00 | 2025-12-10 09:00:00 |

With the inputs given earlier, only ID `101` is returned.

Meaningful variations:

| Input Change | Expected ID Set |
| --- | --- |
| All four filters | `101` |
| `status = null`, others unchanged | `101`, `102` |
| `minimumTotal = null`, others unchanged | `101`, `104` |
| `fromTime = null`, others unchanged | `101`, `105` |

Each excluded row fails for a different reason. If all sample rows shared the same tenant, status, and date, a SQL statement that accidentally dropped a condition could still appear to return the right results.

Pick distinguishable values whenever two parameters share the same Java type. For instance, if another query accepts both `tenantId` and `accountId` as `Long`, passing `1L` for both can hide a parameter swap.

Assert the exact ID set and relevant values, not just row count. A wrong row can still pass a size-1 assertion.

## 11. bind, foreach, and Repeated Parameter Variants

### 11.1. Values Created by bind

For example:

```xml
<bind name="statusPattern" value="'%' + status + '%'" />
AND status LIKE #{statusPattern, jdbcType=VARCHAR}
```

This assumes `status` is already checked non-null and business rules actually want `LIKE`. The `bind` variable lives in the dynamic SQL context, not necessarily as a DTO field or original `Map` key.

Verify the transformed value, not only the raw `status`. `bind` variables must still go through `#{...}` to be passed as JDBC values.

### 11.2. Lists in foreach

With a named collection, `foreach` emits multiple placeholders and matching mappings. Internal names holding each element are implementation details that can vary across versions.

Do not write diagnostic tools tied to one fixed internal naming pattern and flag any variation as a business bug. Instead, verify the number of bound elements, value order, each element's type, and SQL semantics.

`null`, empty, `null`-element, and oversized lists are separate cases. Having the right number of placeholders in SQL does not prove empty-list policy or database parameter limits are satisfied.

### 11.3. The Same Name Used Multiple Times

When SQL references the same property in two spots, the mapping list repeats that property. That is not inherently a duplicate-name error.

Conversely, if two business parameters should be distinct yet XML accidentally reuses the same property in both slots, the structure stays valid and only distinguishable test data will catch the bug.

## 12. How Caching, Batching, and Transactions Affect Observation

**Caching:** a `SELECT` call may be served from an applicable cache, producing no new JDBC binding to observe. In tests verifying the JDBC path, configure context so the query actually hits the driver—such as using a fresh session and controlling second-level cache if enabled.

**Batching:** values may be set when statements are added to a batch, whereas database execution errors may only surface at flush or commit. Correlate parameter info with the exact batch item and failure point.

**Transactions:** an `UPDATE` receiving the right parameters does not prove data was committed. To confirm durable changes, read back in an appropriate context after a successful commit.

**Spring Boot / MyBatis-Spring:** Mappers normally go through integration-managed sessions and transactions. Observe the actual `DataSource`/factory used by that Mapper; testing a separately constructed plain factory does not prove the Spring app uses the same configuration.

Do not change these mechanisms casually just to get more log lines. First decide whether your test aims to prove SQL structure, JDBC calls, or persisted data state.

## 13. A Repeatable Verification Workflow

1. **Pin down a representative call.** Record statement ID, parameter names, synthetic values, and expected output.
2. **Check the source contract.** Identify scalar, DTO, `Map`, or `@Param` structure; verify property paths.
3. **Build BoundSql for the same input shape.** Confirm dynamic branches, mapping order, and configured type info.
4. **Invoke the actual Mapper.** Verify proxy argument resolution, not just direct calls with a hand-built `Map`.
5. **Observe JDBC when needed.** Confirm positions, values, and conversions on non-sensitive data.
6. **Assert result data.** Use a dataset capable of distinguishing every condition.
7. **Add meaningful variants.** `NULL`, date/time boundaries, decimals, special strings, and collections where applicable.

Do not turn every test into brittle whitespace comparisons of raw SQL strings. Assert meaningful properties: which predicates appear, which mappings occur in what order, and which rows are returned.

These steps are project application guidelines, not confirmation that the code snippets here have been executed in the current environment.

## 14. Quick Diagnostic Table

| Symptom | Where to Investigate |
| --- | --- |
| SQL looks right, bound value is wrong | Naming contract, source object, and parameter expressions |
| Order looks different from Java signature | Compare against final SQL placeholder order, not mechanically against Java signature |
| A mapping is missing compared to expectations | Was its dynamic SQL branch skipped? |
| Mapping is right, driver throws type error | `TypeHandler`, JDBC type, column type, and driver |
| `null` appears in logs, query misses `NULL` columns | Check `=` vs. `IS NULL` |
| No JDBC logs on subsequent call | Cache or another execution path |
| Error surfaces at end of write batch | Batch flush/commit and data of each item |
| Flat `Map` test passes, real Mapper fails | Both call paths supply different parameter shapes |
| Query succeeds, returns wrong data | Test data fails to distinguish parameters or predicates |

## 15. Self-Check

1. Must bind order match Java argument order?
2. When `status` is dropped by dynamic SQL, is position 2 still reserved for `status`?
3. Does `BoundSql` prove the JDBC driver executed the SQL?
4. Why can `map.get(mapping.getProperty())` not serve as a general-purpose resolver?
5. Does a `Parameters` log showing `BigDecimal` prove scale and column storage are right?
6. Does a `SELECT` served from cache necessarily generate a new bind call?
7. Why does test data with only one tenant easily miss bugs?

**Suggested Answers:**

1. No. Order is determined by placeholders and parameter mappings in the final SQL.
2. No. Remaining mappings shift and bind in the new order.
3. No. It describes structure for the supplied input; you must run the actual execution path.
4. There may be nested paths, scalars, `bind`, `foreach`, additional parameters, or other value-storage mechanisms.
5. Not yet. You must inspect actual values, `TypeHandler`, schema, precision/scale, and driver/database behavior.
6. Not necessarily. Results may be returned without hitting JDBC on that call.
7. Dropping or misbinding the tenant predicate can still return the same dataset, letting the test pass despite a broken contract.

Parameter verification stands on solid ground when you link **input name, placeholder position, type conversion, and data result** within one concrete scenario. Those four pieces of evidence separate configuration errors from SQL errors and prevent drawing conclusions just because a statement did not throw an exception.