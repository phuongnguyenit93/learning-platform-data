# TypeHandler on the Parameter-Writing and Result-Reading Paths

## 1. Objectives and Scope

In the **Architecture** chapter of the **MYBATIS** module, TypeHandler is the component bridging Java data types with how values are read and written through JDBC. It enables developer-authored SQL to work with Java objects under a consistent conversion convention.

For example, the application uses the enum `OrderStatus.PAID`, whereas the database stores the character `P`. The Mapper defines the SQL, parameter names, and result structure; TypeHandler is responsible for converting `PAID` to `P` when binding parameters and converting `P` back to `PAID` when reading results.

After this lesson, you can:

- Locate TypeHandler on the parameter-passing path and the result-receiving path.
- Distinguish Java types, JDBC types, and actual column types.
- Read and implement the main methods of `BaseTypeHandler`.
- Understand how MyBatis selects a handler via the registry or explicit configuration.
- Design policies for SQL NULL and invalid data.
- Explain why TypeHandler does not replace dynamic SQL, resultMap, transactions, caching, or batching.

This lesson uses the MyBatis 3 API model. Code snippets focus on the conversion mechanism; executing them requires proper configuration of a data source, JDBC driver, schema, and loaded Mapper.

## 2. Three Type Systems Participating Together

| Type System | Examples | Meaning |
| --- | --- | --- |
| Java type | `String`, `Long`, `BigDecimal`, `OrderStatus` | Values and models inside the application |
| JDBC type | `VARCHAR`, `BIGINT`, `DECIMAL` | Type classification in the JDBC API; represented by MyBatis as `JdbcType` |
| DBMS column type | Character, numeric, temporal, or vendor-specific types | Actual database storage and rules |

The three type systems are related but not identical. A vendor-specific DBMS type may be represented by a driver as `OTHER`; two drivers can also differ when handling the same category of data.

TypeHandler works directly with JDBC APIs such as `PreparedStatement.setString`, `ResultSet.getString`, or `CallableStatement.getString`. It does not alter column types, add schema constraints, or make vendor-specific data types portable across DBMSs.

In particular, the `jdbcType` attribute in a mapping is not a SQL type cast. Setting `jdbcType=VARCHAR` does not mean MyBatis added `CAST(... AS VARCHAR)` to the statement.

## 3. Position in the Data Flow

### 3.1. Parameter-Writing Path

Here, "parameter writing" means binding values to a JDBC statement. It occurs in conditional SELECTs as well, not only in INSERT or UPDATE.

```text
Mapper call with Java arguments
    -> Parameter and dynamic SQL resolution
    -> BoundSql with ParameterMappings
    -> ParameterHandler retrieves value for each position
    -> TypeHandler.setParameter(...)
    -> PreparedStatement.setXxx(...)
    -> JDBC driver and database
```

With the SQL snippet:

```sql
SELECT id FROM purchase_order WHERE status = #{status}
```

MyBatis prepares SQL with a JDBC placeholder:

```sql
SELECT id FROM purchase_order WHERE status = ?
```

Then the appropriate handler converts the Java value and assigns it to the parameter position. JDBC parameter indices start at **1**.

TypeHandler is not expected to return a SQL fragment to be spliced into the statement. Converting an enum to a string is still binding a value, not concatenating SQL text.

### 3.2. Result-Reading Path

```text
JDBC ResultSet
    -> ResultSetHandler identifies mapping
    -> TypeHandler.getResult(...)
    -> ResultSet.getXxx(...)
    -> Converted Java value
    -> Assign property or constructor argument of result object
```

`resultMap` decides which column corresponds to which property. TypeHandler decides which Java type to read that column's value into and under which conversion rules.

If `P` is read yet assigned to an unrelated property, that is a mapping error. If the column is `status` yet the code `P` is wrongly converted into `CANCELLED`, that is a conversion error. The two responsibilities must be distinguished during diagnosis.

### 3.3. Both Directions Are Not Necessarily Configured Identically

You can configure a handler specifically on a parameter without configuring the matching handler in `resultMap`. In that case, successful writing does not prove reading will succeed, and vice versa.

To establish a stable convention, consider both directions:

```text
Java -> JDBC: OrderStatus.PAID -> "P"
JDBC -> Java: "P" -> OrderStatus.PAID
```

For valid data, writing and then reading back is normally expected to preserve the original value's meaning. This does not hold automatically if the two directions use different handlers.

## 4. TypeHandler and BaseTypeHandler Contracts

The `TypeHandler<T>` interface has main entry points equivalent to:

```java
void setParameter(PreparedStatement ps, int index,
                  T parameter, JdbcType jdbcType) throws SQLException;

T getResult(ResultSet rs, String columnName) throws SQLException;

T getResult(ResultSet rs, int columnIndex) throws SQLException;

T getResult(CallableStatement cs, int columnIndex) throws SQLException;
```

The three read variants serve different usage paths: reading by column name, by column index, and reading values from `CallableStatement`, such as OUT parameters of stored procedures when configured appropriately.

Rather than implementing the entire interface directly, a custom handler usually extends `BaseTypeHandler<T>` and implements:

```java
void setNonNullParameter(PreparedStatement ps, int index,
                         T parameter, JdbcType jdbcType) throws SQLException;

T getNullableResult(ResultSet rs, String columnName) throws SQLException;

T getNullableResult(ResultSet rs, int columnIndex) throws SQLException;

T getNullableResult(CallableStatement cs, int columnIndex) throws SQLException;
```

The name `setNonNullParameter` has a specific meaning: in typical usage of `BaseTypeHandler`, this branch is for non-`null` Java parameters. The branch binding SQL NULL is handled in the base class's `setParameter`.

The name `getNullableResult` does not mean the base class will automatically check NULL on behalf of every implementation. The handler must read and preserve NULL semantics for the data type it handles.

## 5. How Does MyBatis Choose a TypeHandler?

### 5.1. The Registry Is Where Handlers Are Looked Up

`TypeHandlerRegistry` holds handler registrations by Java type and, when needed, JDBC type. MyBatis already provides many handlers for common types such as strings, numbers, and supported temporal types.

A way to picture it:

```text
Java type + available JDBC info
    -> Look up registry or use explicitly specified handler
    -> Convert value at bind/read time
```

This is a conceptual model. Actual type info depends on mapping site, signature, parameter object, and result metadata; not every situation has the exact same pair of types available.

### 5.2. Explicit Specification in Mappings

In an XML parameter you can write:

```xml
#{status,
  jdbcType=VARCHAR,
  typeHandler=example.persistence.OrderStatusTypeHandler}
```

In a resultMap:

```xml
<result property="status"
        column="status"
        javaType="example.persistence.OrderStatus"
        jdbcType="VARCHAR"
        typeHandler="example.persistence.OrderStatusTypeHandler" />
```

This makes handler selection explicit right at the SQL statement or result mapping. It is especially useful when the same Java type is stored in multiple formats across different columns.

### 5.3. Registering for a Java Type

Common annotations on handler classes include:

- `@MappedTypes`: declares Java types the handler serves.
- `@MappedJdbcTypes`: restricts or describes associated JDBC types.

These annotations supply information for registration. They do not make the handler class appear automatically in every `Configuration`; the class still must be registered or package-scanned via the corresponding configuration mechanism.

Java configuration example:

```java
configuration.getTypeHandlerRegistry()
             .register(OrderStatusTypeHandler.class);
```

Or declared in the corresponding section of MyBatis XML configuration:

```xml
<typeHandlers>
    <typeHandler handler="example.persistence.OrderStatusTypeHandler" />
</typeHandlers>
```

The two snippets show registration alternatives. There is no need to apply both just to register the same handler.

In Spring Boot integration, scanning TypeHandler packages is a common configuration approach. The rule remains that the handler must be added to the exact `Configuration` of the `SqlSessionFactory` the Mapper uses, especially when the application has multiple data sources.

### 5.4. Meaning of includeNullJdbcType

When resolving certain result mappings, MyBatis may know the Java type without having a JDBC type specified when choosing a handler. In that case, lookup can happen with a `null` JDBC key.

The annotation:

```java
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
```

allows registering the additional lookup case where no concrete JDBC type is present. Here `null` means **missing type info during lookup**, not a SQL NULL data cell.

Do not confuse `includeNullJdbcType=true` with automatically turning NULL into a default value. It does not alter the empty/null data policy inside the handler.

The registry also has fallback selection mechanisms depending on the set of registered handlers. When there are multiple handlers for the same Java type, prefer explicit configuration on mappings with differing requirements instead of relying on an obscure implicit choice.

## 6. Example: Java Enum and Character Codes in the Database

### 6.1. Data Convention

Suppose table `purchase_order` has a character-type column `status` using these codes:

| Java Value | Code Stored in status Column | Meaning |
| --- | --- | --- |
| `OrderStatus.NEW` | `N` | New order |
| `OrderStatus.PAID` | `P` | Paid |
| `OrderStatus.CANCELLED` | `C` | Cancelled |
| `null` | SQL NULL | No status yet, valid only if schema and business allow |

The example's policy is:

- Preserve SQL NULL as Java `null`.
- Do not treat empty strings as NULL.
- Do not automatically convert lowercase to uppercase.
- Throw an error when reading a code outside `N`, `P`, `C`.

These choices must align with real data. If legacy data has trailing spaces or extra codes, design explicit handling rather than silently guessing meaning.

### 6.2. Enum Holding Stable Storage Codes

```java
package example.persistence;

public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String databaseCode;

    OrderStatus(String databaseCode) {
        this.databaseCode = databaseCode;
    }

    public String getDatabaseCode() {
        return databaseCode;
    }
}
```

Using a dedicated code decouples the Java enum name from the storage format. Renaming `NEW` in Java does not force changing code `N`, provided the data convention is maintained.

### 6.3. Handler for Both Write and Read Paths

```java
package example.persistence;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public final class OrderStatusTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        ps.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet rs,
            String columnName) throws SQLException {
        return decode(rs.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet rs,
            int columnIndex) throws SQLException {
        return decode(rs.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(
            CallableStatement cs,
            int columnIndex) throws SQLException {
        return decode(cs.getString(columnIndex));
    }

    private OrderStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }

        for (OrderStatus status : OrderStatus.values()) {
            if (status.getDatabaseCode().equals(code)) {
                return status;
            }
        }

        throw new SQLException("Invalid order status code");
    }
}
```

`getString` returns `null` when the read value is SQL NULL, so the example does not need to call `wasNull()` after reading the string. For JDBC getters returning primitives like `getInt`, handling differs and is explained next.

The handler holds no per-request mutable state. Registered handler instances can be reused; a design without shared mutable data avoids race conditions between calls.

The error message here suffices to report conversion failure. In real products, adding observability context must follow the application's logging practices and avoid arbitrarily placing sensitive data inside exceptions.

### 6.4. Result Object and Mapper

```java
package example.persistence;

public class OrderSnapshot {
    private Long id;
    private OrderStatus status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }
}
```

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderSnapshot findById(@Param("id") Long id);

    int insert(
        @Param("id") Long id,
        @Param("status") OrderStatus status
    );

    int updateStatus(
        @Param("id") Long id,
        @Param("status") OrderStatus status
    );
}
```

### 6.5. XML Explicitly Specifying Both Conversion Directions

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.OrderMapper">
    <resultMap id="orderSnapshotMap"
               type="example.persistence.OrderSnapshot">
        <id property="id" column="id" />
        <result property="status"
                column="status"
                javaType="example.persistence.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="example.persistence.OrderStatusTypeHandler" />
    </resultMap>

    <select id="findById" resultMap="orderSnapshotMap">
        SELECT id, status
        FROM purchase_order
        WHERE id = #{id, jdbcType=BIGINT}
    </select>

    <insert id="insert">
        INSERT INTO purchase_order (id, status)
        VALUES (
            #{id, jdbcType=BIGINT},
            #{status, jdbcType=VARCHAR,
              typeHandler=example.persistence.OrderStatusTypeHandler}
        )
    </insert>

    <update id="updateStatus">
        UPDATE purchase_order
        SET status = #{status, jdbcType=VARCHAR,
                       typeHandler=example.persistence.OrderStatusTypeHandler}
        WHERE id = #{id, jdbcType=BIGINT}
    </update>
</mapper>
```

Here, the handler is specified explicitly so the conversion rule is immediately visible on each path. Once properly registered globally for `OrderStatus` and handler selection is verified, some `typeHandler` attributes can be omitted.

Choosing global registration or local configuration is a scoping decision. Both approaches do not need to be used together as a prerequisite for the example to work.

### 6.6. Tracing a Write Followed by a Read

Suppose we call:

```java
mapper.insert(1001L, OrderStatus.PAID);
OrderSnapshot order = mapper.findById(1001L);
```

Within an appropriate transaction and configuration context:

1. The Mapper picks the `OrderMapper.insert` statement by full namespace.
2. The `status` parameter has value `OrderStatus.PAID`.
3. The handler calls `ps.setString` with value `P` at the exact placeholder position.
4. When reading the record, `resultMap` selects the handler for column `status`.
5. The handler reads string `P` and returns `OrderStatus.PAID`.
6. MyBatis sets the enum on the `status` property of `OrderSnapshot`.

Commit, rollback, duplicate-ID checks, and state-transition authorization remain separate responsibilities. TypeHandler only ensures value representation conventions at the Java–JDBC boundary.

## 7. SQL NULL: Where Semantic Data Is Easily Lost

### 7.1. Binding a Null Value

In standard `BaseTypeHandler` usage, if the parameter is Java `null`, the base class executes the SQL NULL binding branch rather than calling `setNonNullParameter`.

Therefore, adding the following inside `setNonNullParameter` does not solve NULL policy as many expect:

```java
if (parameter == null) {
    // Do not expect this branch to handle NULL in the base class's standard flow.
}
```

When binding NULL, the JDBC driver may require an appropriate SQL type. Declaring `jdbcType=VARCHAR` for nullable parameters expresses the needed type. If the mapping omits it, MyBatis has the `jdbcTypeForNull` setting as a general fallback, yet one global value does not necessarily fit every column and every driver.

If truly custom NULL-writing behavior is required, design at the appropriate contract, such as taking full control of `setParameter`, instead of only editing `setNonNullParameter`. However, business policies like "if status is omitted, keep the existing value" should usually be expressed in the UPDATE statement or service logic, not hidden inside a handler.

### 7.2. Reading Primitive Types from JDBC

Consider a JDBC getter:

```java
int value = rs.getInt(columnName);
```

which can return `0` when the column is SQL NULL. If the handler immediately returns `Integer.valueOf(value)`, SQL NULL data has been turned into the number 0.

How to preserve semantics:

```java
int value = rs.getInt(columnName);
return rs.wasNull() ? null : Integer.valueOf(value);
```

`wasNull()` reflects the most recent column read, so it must be checked immediately after the relevant getter. Reference-type getters like `getString` typically already return `null` directly on SQL NULL.

In MyBatis 3.5+, do not rely on `BaseTypeHandler` to automatically run `wasNull()` on behalf of custom reading logic. Subclass handlers must take responsibility for handling that case properly.

### 7.3. NULL, Empty Strings, and Default Values

The three values below can carry distinct meanings:

```text
SQL NULL    -> no value
""          -> a string exists, of length 0
"N"         -> status code NEW exists
```

Behavior with empty strings can also vary by DBMS. Do not assume all systems store and read empty strings identically.

If a handler turns every unknown value into `NEW`, the application can mask data errors. If business requires an `UNKNOWN` state, define an explicit policy and accept that collapsing all unrecognized codes into one value loses information on write-back.

### 7.4. Handler Null Return and Property Assignment

A handler returning `null` is not the whole mapping story. MyBatis also has rules regarding invoking setters for null values, primitive properties, result objects, and constructor mapping.

Hence, if a Java object has a default field initializer, inspect the mapping's null-assignment configuration too. Do not test only the handler in isolation and conclude the final object definitely gets that same value.

## 8. How Does TypeHandler Differ from resultMap and Dynamic SQL?

| Component | Question It Answers | Example |
| --- | --- | --- |
| Mapper/mapped statement | Which operation is invoked? | `OrderMapper.updateStatus` |
| Dynamic SQL | Which SQL segments appear in this call? | Whether to include a `status` filter condition |
| Parameter mapping | Which value goes to which placeholder? | `status` property bound to the second parameter position |
| TypeHandler | How is that value read/written via JDBC? | `PAID` converts to `P` |
| resultMap | Which column goes to which property or constructor? | `status` column goes into `OrderSnapshot.status` |
| Transaction | Which operations commit or roll back together? | Inserting order and updating stock |

A common point of confusion is filtering by a nullable status:

```xml
WHERE status = #{status, jdbcType=VARCHAR,
                 typeHandler=example.persistence.OrderStatusTypeHandler}
```

If `status` is null, the handler can technically bind SQL NULL. However, the expression `status = NULL` does not have the semantics of finding rows with NULL like `status IS NULL`.

To distinguish "do not filter," "filter by a status," and "filter for NULL rows," design appropriate parameters and dynamic SQL. TypeHandler does not rewrite the `=` operator into `IS NULL`.

Similarly, TypeHandler only participates in the `#{...}` binding path. `${...}` performs direct text substitution into SQL, not passing values through TypeHandler as in a prepared statement. Do not use `${...}` as a substitute for type conversion.

## 9. Default Enum Handlers and Reasons to Use Custom Codes

MyBatis provides built-in enum handlers. `EnumTypeHandler` ordinarily works with enum names; `EnumOrdinalTypeHandler` works with enum positions by declaration order.

If Java has:

```java
enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

then the name `PAID`, its numeric ordinal, and the business code `P` are three different conventions. A column storing `P` does not become compatible automatically just because the Java type is an enum.

In particular, storing ordinals couples data to declaration order. Adding or reordering enum constants can give old numbers different meanings unless strictly managed.

Custom code-based handlers are useful when:

- An existing schema already defines codes different from Java names.
- Multiple applications share one stable code convention.
- Java enum constants need renaming while keeping data representation unchanged.

Do not write a custom handler if a built-in handler already satisfies the storage contract. Every extra handler is conversion code that must be maintained and tested.

## 10. Scope and Design Limits

### 10.1. One Java Type May Have Multiple Representations

If column `order_status` stores `N/P/C` while a column in an integrated system stores `NEW/PAID/CANCELLED`, registering one global handler for all `OrderStatus` usages may be too broad.

Options include:

- Specifying separate handlers at individual mappings.
- Using distinct Java types when they genuinely represent distinct data contracts.
- Normalizing the schema when project conditions allow.

Do not rely on registration order of multiple handlers for the same type to produce hard-to-predict behavior.

### 10.2. Handler Converts One Value at the JDBC Boundary

TypeHandler fits converting one Java value to one JDBC value or vice versa. It is not a general mechanism for splitting one object across multiple columns or assembling a multi-table relationship.

If a value object needs two columns `amount` and `currency`, property mapping, constructor mapping, or an intermediate model is usually more suitable than trying to hide that entire structure inside a single-column handler.

### 10.3. Do Not Put Business Logic or Side Queries Inside Handlers

A handler should not check "is this user allowed to cancel the order," call network services, or query additional tables while converting a status code.

Such behaviors make processing latency unpredictable, increase resource error risks, and hide data accesses. State-transition rules and authorization belong to the business layer; handlers merely represent values.

### 10.4. Performance Scales with Conversion Count

When reading thousands of rows, a handler can be called many times. Conversions should be simple, avoid allocating expensive resources per value, and hold no unsynchronized shared mutable caches.

The three-code enum example uses a small loop for readability. For large code sets where profiling shows optimization is needed, an immutable lookup structure initialized once can be used.

Do not optimize by turning handlers into a business-data cache. Query caches and application caches have different lifecycles, consistency rules, and responsibilities.

## 11. Transactions, Batching, Caching, and Temporal Types

**Transactions:** a value successfully bound by a handler does not mean the operation has committed. Drivers, data constraints, or other statements in the same transaction can still fail.

**Batching:** handlers participate when setting parameter values; database-side data errors may only surface when the batch executes or flushes. Distinguish Java conversion errors from batch-write execution errors.

**Caching:** some reads may be served from cache rather than a fresh ResultSet, so read-handler invocations should not be used as an exact counter of all Mapper calls.

**Temporal types:** choosing the right handler for `LocalDateTime`, `Instant`, or other types does not by itself resolve all time-zone conventions. Column meaning, JDBC types, driver capabilities, and business contracts must align. Do not assign an arbitrary time zone just to make conversions pass.

These points show that TypeHandler is one link in consistent mapping, while correctness of the whole operation must be ensured across the pipeline.

## 12. Diagnosing Errors Along the Path

| Symptom | Causes to Consider | What to Check |
| --- | --- | --- |
| Enum written as name instead of code | Desired handler was not selected | Registration, Java type, and parameter configuration |
| Write works but reading enum fails | Read-side mapping uses a different convention | resultMap and handler used during reads |
| No handler found for Java type | Missing registration or mismatched type info | Right Configuration, Java type, and JDBC type |
| Binding null rejected by driver | Incompatible JDBC type for NULL | Local `jdbcType` and `jdbcTypeForNull` |
| NULL turns into 0 | Primitive JDBC getter not checked with `wasNull()` | Nullable reading logic of the handler |
| Old code interpreted as another status | Ordinal usage or changed code contract | Historical data and compatibility strategy |
| Read handler not called on every SELECT | Results may come from cache | Execution path and cache configuration |
| Works on one data source, fails on another | Different registries or drivers | Actual factory and per-source configuration |

When troubleshooting, inspect in sequence:

1. Which statement and parameter/result mapping is executing?
2. What are the actual Java value and type?
3. Which handler did the mapping select?
4. Which JDBC method and type did the handler invoke?
5. Do the driver and column data conform to the expected convention?

Do not guess and change SQL and handlers at the same time. Pinpointing the exact broken boundary keeps changes smaller and easier to verify.

## 13. Scenarios to Test When Applying

A proper handler needs tests for both conversion logic and integration with MyBatis and the target driver.

| Scenario | Expected Outcome in the Example |
| --- | --- |
| Write `OrderStatus.NEW` | Binds string `N` |
| Write `OrderStatus.PAID` | Binds string `P` |
| Write `OrderStatus.CANCELLED` | Binds string `C` |
| Write Java `null` with VARCHAR mapping | Binds SQL NULL with appropriate type |
| Read codes `N`, `P`, `C` | Receives corresponding enum |
| Read SQL NULL | Receives Java `null` per mapping policy |
| Read code `X` or empty string | Raises conversion error per chosen policy |
| Write then read back through Mapper | Preserves status semantics |
| Switch data source or driver | Re-verifies column type and NULL behavior |

Unit tests can verify the handler calls the right JDBC methods and decodes values properly. However, testing a handler in isolation does not prove MyBatis selected it in the real Mapper.

Integration tests should use realistic or representative application configuration, actual Mappers, and the target DBMS. Verify the raw value stored in the column rather than only reading back through the same handler; if both directions are wrong in mutually compatible ways, a simple round-trip check can miss storage-contract bugs.

The scenarios above are guidance for projects applying the lesson, not confirmation that the code snippets have been executed in the current environment.

## 14. Knowledge Self-Check

1. Why does a conditional SELECT `WHERE status = #{status}` still use TypeHandler's parameter-writing path?
2. How do `resultMap` and TypeHandler split responsibilities when mapping column `status` into an enum?
3. Why is writing `if (parameter == null)` inside `setNonNullParameter` not the standard way to handle NULL when using `BaseTypeHandler`?
4. Does `includeNullJdbcType=true` turn SQL NULL into a default enum?
5. If `ResultSet.getInt` returns 0, how do you distinguish an actual 0 from SQL NULL?
6. Why is write-then-read verification insufficient to prove the database is storing the exact code `P`?
7. If two columns use two different code conventions for the same enum, how should handler registration scope be considered?

**Answer hints:**

1. The enum value must be bound into the JDBC placeholder before executing SELECT; parameter binding does not mean writing a record.
2. `resultMap` selects the column and target destination; the handler converts the column's JDBC representation to a Java value.
3. The base class has a dedicated branch for null parameters and normally does not pass null into `setNonNullParameter`.
4. No. It expands registration/lookup cases when no concrete JDBC type info is available.
5. Call `wasNull()` immediately after the relevant getter.
6. Both conversion directions could share a wrong representation relative to the contract; verify the raw stored value.
7. Configure handlers per individual mapping or use distinct representation types; avoid a global registration that misapplies to one of the two columns.

When tracing data through MyBatis, clearly separate **selecting SQL, selecting parameter or property sites, converting values, and managing transactions**. TypeHandler does one specific job well: keeping Java and JDBC representations aligned with the designed contract.