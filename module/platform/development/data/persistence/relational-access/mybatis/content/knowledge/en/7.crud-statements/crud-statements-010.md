# Configuring Timeouts and Statement-Level Execution Attributes

## Lesson Objectives

Two SQL statements in the same application can have very different execution requirements. A screen-serving query needs fast responses; an export task may read many rows; an `UPDATE` must cap wait times and participate in a business transaction. MyBatis lets you configure several attributes on each mapped statement instead of forcing identical settings across all statements.

This lesson belongs to the **CRUD Statements** chapter of the **MYBATIS** module. It connects developer-authored SQL with JDBC execution attributes while clarifying relationships with Mappers, `SqlSession`, result mapping, transactions, caching, batching, testing, and Spring Boot integration.

After this lesson, you can:

- Configure global default timeouts and per-statement timeouts.
- Distinguish statement timeouts from pool timeouts, network timeouts, and transaction deadlines.
- Choose `statementType`, `fetchSize`, and `resultSetType` accurately.
- Understand the scope of `useCache`, `flushCache`, and `resultOrdered`.
- Recognize which attributes apply to `SELECT` and which belong to write operations.
- Verify effective settings through metadata and runtime behavior.

## 1. Statements Are the Configuration Unit, Not Whole Requests

A mapped statement has an identifier such as:

```text
example.OrderMapper.findRecent
```

It holds SQL, parameter metadata, result mappings, and related execution options. On each invocation, dynamic SQL and parameters produce a concrete `BoundSql` that flows through the execution components.

```mermaid
flowchart TD
    A[Global defaults in Configuration] --> M[MappedStatement]
    B[Attributes declared on the statement] --> M
    M --> S[Prepare JDBC statement]
    T[Remaining transaction time if any] --> S
    D[Driver capabilities and settings] --> S
    S --> Q[Execute and retrieve results]
    Q --> R[Map to Java objects]
```

A statement timeout does not automatically bound steps like request authentication, thread waiting, acquiring a connection, running multiple queries, calling external services, or serializing results to JSON.

If a service executes three statements, each having a 5-second timeout does not mean the overall service has a 5-second deadline.

## 2. Start with Intentional Global Defaults

In `mybatis-config.xml`:

```xml
<settings>
    <setting name="defaultStatementTimeout" value="10"/>
    <setting name="defaultFetchSize" value="100"/>
</settings>
```

`defaultStatementTimeout` is expressed in seconds. `defaultFetchSize` is a row-count hint for JDBC result fetching, not a limit on how many rows are returned.

Values 10 and 100 are only examples. They must be chosen based on features, driver, database engine, and application measurements.

Equivalent Java configuration:

```java
configuration.setDefaultStatementTimeout(10);
configuration.setDefaultFetchSize(100);
```

These are two declaration paths for different setups. There is no need to repeat the same value in multiple places just to be sure it applies; identify the configuration source and inspect the runtime object after initialization.

### What Does Omitting Timeout Mean?

If no per-statement timeout and no MyBatis default apply, behavior depends on the driver, JDBC statement, and database-side limits. Do not assume omitting it in XML means the whole system has no limits whatsoever.

In `Statement.setQueryTimeout` semantics, 0 means setting no query timeout limit via that JDBC mechanism. It does not disable all other driver, pool, transaction, or server timeouts.

Do not use negative numbers as a custom convention for "unlimited" if the API/driver does not support it. Invalid values may be rejected during statement preparation.

## 3. Setting Per-Statement Timeouts for SELECT, INSERT, UPDATE, and DELETE

### 3.1. SELECT for UI Screens

```xml
<select id="findRecent"
        resultMap="orderRowMap"
        timeout="5">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
</select>
```

This statement requests a custom 5-second timeout instead of the global default along the standard configuration path.

`LIMIT` is PostgreSQL syntax chosen for the example; other engines may need different pagination syntax. `limit` must still be validated in Java, such as within `1..100`. Timeout does not replace row-count limits.

### 3.2. Conditional Status UPDATE

```xml
<update id="markPaid" timeout="3">
    UPDATE orders
    SET status = 'PAID'
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND status = 'NEW'
</update>
```

Timeout governs one execution aspect; tenant and status conditions protect scope and update rules. Do not drop business conditions just because a statement has a short timeout.

### 3.3. INSERT and DELETE

```xml
<insert id="insertAudit" timeout="3">
    INSERT INTO order_audit (order_id, action)
    VALUES (#{orderId}, #{action})
</insert>

<delete id="deleteExpiredTokens" timeout="5">
    DELETE FROM login_tokens
    WHERE expires_at &lt; #{cutoff}
</delete>
```

In XML, `<` inside SQL must be escaped as `&lt;` or wrapped in an appropriate `CDATA` block. That is an XML requirement, not a timeout option.

A `DELETE` can affect many rows before hitting an execution issue. Therefore, manage transactions and error handling properly; do not treat timeout as a cap on how many records may be modified.

## 4. Statement Timeout Differs from Other Timeouts

| Mechanism | Primary Scope | Configurable via Mapper XML `timeout`? |
| --- | --- | --- |
| Pool connection acquisition timeout | Waiting for the data source to supply a connection | No |
| Driver connect timeout | Connecting to the server per driver | No |
| Socket/network read timeout | Waiting on network I/O per driver | No |
| JDBC statement/query timeout | Statement execution per JDBC/driver support | Yes, MyBatis forwards suitable requests to JDBC |
| Transaction timeout | Bounding the transaction unit per transaction manager | Not via a statement attribute alone |
| Server-side statement or lock wait limit | Database engine mechanism | Must be configured server/session-side per product |
| Request deadline | Budget for the entire request | No |

For example, if the pool is exhausted and the application waits 15 seconds for a connection, a statement with `timeout="3"` cannot guarantee the request fails after 3 seconds, because the JDBC statement has not yet been prepared or executed.

Similarly, SQL may finish while the application still spends time mapping, running business logic, or writing responses. Do not use statement timeout as a catch-all timer for arbitrary Java code.

### Units Are Not Identical Across Layers

MyBatis statement timeouts use seconds. Pools or drivers may use milliseconds or other units depending on the property. Do not copy the number 5 from one property to another assuming the same unit.

When documenting settings, always include the unit and scope, such as "statement timeout 5 seconds" or "pool acquisition timeout 2,000 milliseconds."

## 5. Transaction Timeouts Can Shorten Effective Duration

Suppose:

```text
Statement-specific timeout: 10 seconds
Remaining transaction time: 2 seconds
```

If the transaction integration supplies remaining time and the execution path applies it to the JDBC statement, the effective limit may be shortened to fit the transaction.

This does not mean MyBatis creates a 2-second transaction timeout from XML. It receives the information from the active transaction mechanism if that mechanism supports it.

In MyBatis–Spring, the transaction manager and participating resources govern this behavior. A declaration such as `@Transactional(timeout = ...)` must be understood within the proper Spring setup, not as a timer guaranteed to interrupt every line of Java inside the method.

To know a statement's effective timeout, check:

1. Statement-specific timeout.
2. `Configuration` default when no statement-level value is set.
3. Active transaction context and remaining time if applied.
4. Driver settings and server limits.
5. When the statement is prepared/executed, especially with batching or statement reuse.

## 6. When Timeout Occurs, What Must the Application Do?

Drivers can report errors via `SQLException`, including cases represented as `SQLTimeoutException`. MyBatis or Spring may wrap/translate exceptions via their own mechanisms.

Do not rely solely on a message string or assume every timeout surfaces as the exact same exception class across all boundaries.

### 6.1. Do Not Treat Timeout as an Empty Result

```text
SELECT ran successfully with zero rows
```

differs from:

```text
Could not complete SELECT within execution constraints
```

If you catch a timeout and return an empty list, callers may assume data does not exist and make wrong business decisions.

### 6.2. Finalize Transaction According to Error State

A single statement timeout does not define commit/rollback policy for the whole business flow. Some engines also put a transaction into an aborted state requiring rollback after errors; details depend on the error and product.

In standalone MyBatis, if the unit of work is no longer valid, roll back and close the session. In Spring, let the error propagate through transaction management per configured rollback rules; avoid swallowing exceptions and accidentally committing remaining work.

### 6.3. Do Not Blindly Retry Write Operations

With timeouts or connection drops, the application must understand the error type and timing. When outcomes are indeterminate, the write may have been processed without the expected response arriving.

Retry policies must consider idempotency, request identifiers, and transaction state. Raising timeouts or retrying immediately does not substitute for diagnosing slow queries or lock waits.

## 7. statementType: Selecting the JDBC Statement Type

| Value | Corresponding JDBC Type | Typical Use |
| --- | --- | --- |
| `PREPARED` | `PreparedStatement` | SQL with value parameters; MyBatis's normal choice |
| `STATEMENT` | `Statement` | SQL executed as text via `Statement` mechanics |
| `CALLABLE` | `CallableStatement` | Calling stored procedures/functions per driver syntax and support |

Explicit declaration example:

```xml
<select id="findById"
        resultMap="orderRowMap"
        statementType="PREPARED"
        timeout="3">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>
```

`PREPARED` works with `#{...}` so MyBatis builds parameter mappings and binds values. Switching to `STATEMENT` is not a general optimization and loses `PreparedStatement` parameter binding.

Do not switch to `${...}` to work around choosing the wrong statement type. `${...}` interpolates SQL text and must be controlled structurally rather than replacing data binding.

`CALLABLE` also involves `IN`/`OUT` parameters, result sets, and procedure update counts. Choosing `CALLABLE` does not automatically map every procedure output to an arbitrary Java type.

## 8. fetchSize: Result-Fetching Hint, Not Pagination

```xml
<select id="scanOrders"
        resultMap="orderRowMap"
        fetchSize="200"
        resultSetType="FORWARD_ONLY"
        timeout="30">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY id
</select>
```

`fetchSize="200"` requests a fetch batch size per JDBC/driver capability. It does not automatically add:

```sql
LIMIT 200
```

and does not guarantee Java memory holds only 200 objects.

If the method returns `List<OrderRow>`, the application still collects the entire result into the `List` even if the driver fetches rows in chunks. Handling large datasets requires considering return types, cursors/result handlers, session lifecycles, and driver fetching behavior.

### The Driver Governs Many Details

One driver may require extra settings or a specific transaction mode to stream rows incrementally. Another driver may treat fetch size as a hint or enforce its own rules.

Do not copy special values from one driver to another. Test against your actual version, auto-commit configuration, and database engine.

`fetchSize` is used for data-returning statements like `SELECT` in standard configuration. Do not arbitrarily add `fetchSize` to `<insert>`, `<update>`, or `<delete>` when those elements do not support it in MyBatis's XML schema.

## 9. resultSetType: JDBC Result Navigation Capability

Common options include:

| Value | General Meaning |
| --- | --- |
| `FORWARD_ONLY` | Iterate forward through results |
| `SCROLL_INSENSITIVE` | Scrollable results that generally do not reflect subsequent changes directly per supported mechanism |
| `SCROLL_SENSITIVE` | Scrollable results sensitive to changes per driver/engine capability |
| `DEFAULT` | Let default configuration decide instead of forcing a specific type here |

Actual scrollability and support level must be verified with the driver. Do not assume every driver supports every option or behaves identically.

`resultSetType` is not transaction isolation level. Switching from `FORWARD_ONLY` to a scroll type does not replace `READ_COMMITTED`, `REPEATABLE_READ`, or locking policies.

Nor does it turn a `List` into a cursor in the Java API. Mapper return types and consumption mechanisms are separate decisions.

Only request scrollability when genuinely needed. Additional capabilities can affect how the driver buffers data and holds resources.

## 10. useCache and flushCache: Understanding Cache Scope Accurately

### 10.1. SELECT

```xml
<select id="findRecent"
        resultMap="orderRowMap"
        timeout="5"
        useCache="false"
        flushCache="false">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
</select>
```

In standard configuration, `SELECT` defaults to using second-level cache if an applicable cache exists, and does not flush caches. However, whether a cache is attached and whether cache hits happen still depend on configuration and context.

`useCache="false"` does not disable `SqlSession` local cache. Nor does it disable service-level, HTTP, or database caches.

If you suspect a query is not reaching JDBC, inspect session context and cache layers rather than looking at a single flag.

### 10.2. INSERT, UPDATE, DELETE

Normal write statements default to requesting cache flushing per MyBatis rules. You can declare it explicitly for readability:

```xml
<update id="markPaid" timeout="3" flushCache="true">
    UPDATE orders
    SET status = 'PAID'
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND status = 'NEW'
</update>
```

Do not disable `flushCache` just to save cost without evaluating stale-data risks. Second-level caches belong to namespaces or explicitly shared caches via configuration; they do not automatically know about every table and write source system-wide.

Cache management timing and outcomes also relate to sessions and transactions. Do not think of flushing cache as committing data.

### 10.3. SELECT That Modifies Data

Some engines have write statements returning result sets, such as `INSERT ... RETURNING`. In MyBatis versions supporting the corresponding mechanism, the statement can be declared along the `SELECT` path to map results, accompanied by `affectData` and suitable cache settings.

This is a special-purpose case. Do not assume every `<select>` is strictly read-only, nor add `affectData` to ordinary read queries.

## 11. resultOrdered: Optimizing Mapping When Order Is Guaranteed

This attribute is useful for nested result mappings, such as an order with multiple line items.

```xml
<select id="findOrdersWithLines"
        resultMap="orderWithLinesMap"
        resultOrdered="true">
    SELECT o.id AS order_id,
           l.id AS line_id,
           l.product_name
    FROM orders o
    LEFT JOIN order_lines l ON l.order_id = o.id
    WHERE o.tenant_id = #{tenantId}
    ORDER BY o.id, l.id
</select>
```

`resultOrdered="true"` informs MyBatis that rows belonging to the same parent result are grouped contiguously per the query contract, allowing nested results to be processed under that assumption.

It does not automatically add `ORDER BY` or re-sort out-of-order rows. Enable it only when the SQL genuinely guarantees the ordering condition required for that mapping.

If rows for the same parent can appear interleaved after other parents, enabling the flag under a false assumption can corrupt mapped results. Test with multiple parents and multiple children, not just a single order.

`resultOrdered` is not an option for replacing pagination or arbitrarily deduplicating rows.

## 12. Other Statement Attributes Must Match Statement Types

| Attribute | Primary Purpose | What Must Not Be Inferred |
| --- | --- | --- |
| `parameterType` | Describes parameter type per configuration | Does not validate bounds or authorization |
| `resultType` / `resultMap` | Selects how returned data is mapped | Does not force `SELECT` to have exactly one row |
| `databaseId` | Picks statement variant matching configured database ID | Does not translate SQL across all engines |
| `useGeneratedKeys` | Uses JDBC key retrieval where supported | Does not create a key-generation strategy in the schema |
| `keyProperty`, `keyColumn` | Specifies key target property and source column | Does not turn update count into Mapper return ID |
| `resultSets` | Names result sets when mapping multiple result sets | Not row count or fetch size |
| `lang` | Picks language driver for script processing | Does not replace transaction manager or JDBC driver |

Not every attribute in the table is allowed on every element. Follow the DTD/schema of `<select>`, `<insert>`, `<update>`, `<delete>` and your MyBatis version's capabilities.

Names like `executorType` or `batchSize` are not arbitrary attributes you can add to an `<update>` to switch that single statement into batch mode. Executors are selected at the session/template level; batching must be designed at the execution layer.

## 13. Example: One Mapper with Different Statement Policies

Suppose an `orders` table has `id`, `tenant_id`, `status`, `created_at`. `OrderRow` is a JavaBean with `id`, `status`, `createdAt` and matching getters/setters; timestamps are mapped per the chosen schema.

### Interface

```java
package example;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderRow> findRecent(
        @Param("tenantId") long tenantId,
        @Param("limit") int limit
    );

    int markPaid(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

### Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.OrderMapper">
    <resultMap id="orderRowMap" type="example.OrderRow">
        <id property="id" column="id"/>
        <result property="status" column="status"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="findRecent"
            resultMap="orderRowMap"
            statementType="PREPARED"
            timeout="5"
            fetchSize="100"
            resultSetType="FORWARD_ONLY"
            useCache="false"
            flushCache="false">
        SELECT id, status, created_at
        FROM orders
        WHERE tenant_id = #{tenantId}
        ORDER BY created_at DESC, id DESC
        LIMIT #{limit}
    </select>

    <update id="markPaid"
            statementType="PREPARED"
            timeout="3"
            flushCache="true">
        UPDATE orders
        SET status = 'PAID'
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
          AND status = 'NEW'
    </update>
</mapper>
```

Assume the Mapper is registered in the factory and compatible libraries exist. The service must validate tenant permissions, ID, and `limit` before calling.

For `markPaid`, count 1 is the normal expected result on a standard executor. Count 0 can mean no record in that tenant or status is no longer `NEW`; timeout is a different error scenario and must not be turned into count 0.

Two statements in the same namespace can still carry different timeouts and cache policies. Those differences should reflect functional needs rather than bumping numbers in one place just to make errors disappear.

## 14. Verifying Active Configuration Metadata

Obtain the actual factory serving the Mapper to inspect:

```java
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.session.Configuration;

Configuration configuration = activeFactory.getConfiguration();
MappedStatement statement = configuration.getMappedStatement(
    "example.OrderMapper.findRecent"
);

System.out.println("resource=" + statement.getResource());
System.out.println("globalTimeout="
    + configuration.getDefaultStatementTimeout());
System.out.println("statementTimeout=" + statement.getTimeout());
System.out.println("globalFetchSize=" + configuration.getDefaultFetchSize());
System.out.println("statementFetchSize=" + statement.getFetchSize());
System.out.println("statementType=" + statement.getStatementType());
System.out.println("resultSetType=" + statement.getResultSetType());
System.out.println("useCache=" + statement.isUseCache());
System.out.println("flushCache=" + statement.isFlushCacheRequired());
System.out.println("resultOrdered=" + statement.isResultOrdered());
```

This snippet assumes `activeFactory` is the factory actually used at runtime. Building a new factory from freshly edited XML only proves the new config parses, not that live requests use it.

Statement metadata combined with global settings explains the inputs to execution. If no per-statement value is set, trace fallbacks; if transactions or plugins exist, also inspect modifications along the JDBC preparation path.

Do not mutate a `Configuration` shared by multiple threads as a quick test. Apply changes through initialization or a designed reload workflow.

### Verifying SQL and Context

If the statement uses dynamic SQL, obtain `BoundSql` with the proper parameter structure to see the actual SQL. When diagnosing a timeout, also record pool wait time, execution time, and lock wait state when valid evidence exists.

Measuring total Mapper call duration alone cannot separate those parts. Logs must avoid exposing passwords, tokens, or sensitive parameter data.

## 15. Time Budgeting by Feature

A feature with a 15-second request deadline may allocate different budgets across connection acquisition, query execution, result processing, and response transmission. Do not sum multiple configured timeouts assuming they cover total elapsed time by a neat formula.

Thinking checklist:

| Stage | Question to Answer |
| --- | --- |
| Acquiring connection | How long can we wait before reporting overload? |
| Lock waits and running SQL | What limits exist on statement or server? |
| Network I/O | If the server stops responding, how does the driver detect it? |
| Reading and mapping results | Are row counts and memory usage bounded? |
| Retries | Are retries permitted and is budget remaining? |
| Completing transaction | If commit fails, how does the app report and verify the outcome? |

Data-export queries, background jobs, and interactive requests may need distinct policies. Raising the timeout for one long job is not a reason to raise the global default for every statement.

If SQL regularly hits limits, inspect execution plans, data volume, indexes, and lock contention. Timeouts are a safety limit, not a query optimization technique.

## 16. Testing Execution Attributes

| What to Test | Appropriate Evidence |
| --- | --- |
| Statement overrides defaults | Metadata of the exact `MappedStatement` |
| Timeout works on active driver | Controlled test with prepared statement/delay |
| Pool timeout differs from query timeout | Stage-by-stage observation in isolated contexts |
| Rollback after error | End transaction and read back in an appropriate session |
| Fetch size has intended effect | Driver behavior, memory profile, and data consumption |
| Result set type is supported | Integration test with target driver/engine |
| Cache used or bypassed | Observe JDBC execution in defined session/cache context |
| `resultOrdered` accuracy | Multiple parents with multiple children and guaranteed SQL order |
| Spring integration | Test within the exact transaction, template, and factory used |
| Batching | Verify flush timing, execution, error handling, and commit |

Do not run heavy load queries or hold locks in a shared environment just to demonstrate timeouts. Use a test environment and bounded reproductions, cleaning up resources when errors occur.

Do not write a test asserting failure occurs at exactly millisecond 5,000 when timeout is 5 seconds. Observed timing includes scheduling, driver, and exception-handling overhead. Assert within a reasonable window and verify the protection behavior you care about.

Mocking a Mapper does not prove JDBC applies query timeouts, the driver streams rows incrementally, or the transaction manager shortens timeouts. Those conclusions require integration testing.

## 17. Self-Check

1. Is there a contradiction if a statement has a 3-second timeout while waiting 15 seconds for a pool connection?
2. Does `fetchSize="100"` cap a query to returning at most 100 rows?
3. Does `useCache="false"` disable every MyBatis and application cache?
4. Does `resultOrdered="true"` automatically add `ORDER BY` to a JOIN query?
5. Can a transaction with 2 seconds remaining impose a shorter limit on a statement with a 10-second timeout?
6. Should you add `executorType="BATCH"` onto `<update>` to enable batching for that single statement?
7. Is a timeout after a write operation always sufficient evidence to retry unconditionally?

### Answer Hints

1. No. Waiting for a pool connection and executing a statement are separate stages with separate timeout mechanisms.
2. No. It is a JDBC fetch hint; capping returned rows requires SQL or another suitable mechanism.
3. No. In particular, session local cache and caches outside MyBatis have their own scopes.
4. No. SQL must guarantee the ordering required by the mapping.
5. Possibly, if the transaction mechanism and execution path supply and apply remaining time.
6. No. Executors are selected via session/template mechanisms, not via an arbitrary attribute on `UPDATE`.
7. No. You must evaluate error type, timing, transaction state, and operation idempotency.

A clear execution policy pairs global defaults with statement-level exceptions, verified on the real driver and transaction context. Understanding each attribute's scope helps applications bound resources while preserving SQL contracts, result mapping, and data consistency.