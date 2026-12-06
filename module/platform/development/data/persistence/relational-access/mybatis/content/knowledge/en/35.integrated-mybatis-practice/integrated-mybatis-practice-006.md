# Writing a TypeHandler for Business Values with Custom Codes

A Java enum has names `NEW`, `PAID`, and `CANCELLED`, while the database stores codes `N`, `P`, and `C`. Using name-based enum mapping would cause the application to write or read a representation that violates the column contract.

This hands-on exercise builds a `TypeHandler` converting between business values and storage codes. The handler must work correctly on writes, reads, null values, and unrecognized codes; it is then unit-tested in isolation and tested through a real mapper.

This exercise belongs to the **Integrated Practice** chapter of **MYBATIS**, combining Java models, mappers, `resultMap`, JDBC parameters, and Spring Boot integration. The example uses a closed status set, so an enum is an appropriate model. For an open, dynamically managed code set, consider a value object or another reference model instead of assuming every code must be an enum.

## 1. Defining the Code Contract Before Writing the Handler

| Java Value | Database Code | Meaning |
|---|---|---|
| `OrderStatus.NEW` | `N` | Newly created |
| `OrderStatus.PAID` | `P` | Paid |
| `OrderStatus.CANCELLED` | `C` | Cancelled |
| `null` | SQL `NULL` | No status yet, if allowed by business rules |

Rules of this exercise:

- Codes are case-sensitive strings, never trimmed or case-folded automatically on read.
- Unrecognized codes outside the supported set must be detected, never coerced into another valid status.
- SQL `NULL` is preserved as Java `null`.
- Java null must never be written as `"null"`, an empty string, or an arbitrary default code.
- Renaming enum constants does not change stored codes as long as the code attribute stays intact.

If status is required by business logic, the service or schema must enforce that rule. A handler representing null accurately does not mean every operation is permitted to accept null.

## 2. Creating an Enum with Explicit Codes

```java
package example.order.domain;

public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException(
                    "Order status code must not be null");
        }

        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }

        throw new IllegalArgumentException(
                "Unsupported order status code");
    }
}
```

With three values, this loop is simple and clear. If switching to a lookup map for a larger set, check for duplicate codes during initialization instead of letting one value overwrite another.

### Do Not Store Ordinals for a Custom Code Contract

`ordinal()` depends on the constant's position in the enum declaration. Inserting or reordering constants can shift the numeric meaning stored in the database.

Similarly, `name()` represents the Java constant name, not automatically the business code. This exercise intentionally separates them:

```text
Constant name: PAID
Stored code:   P
```

The default name-based `EnumTypeHandler` and position-based `EnumOrdinalTypeHandler` cannot fulfill the required `N/P/C` code contract.

## 3. Creating a TypeHandler with All Read Paths

```java
package example.order.mybatis;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import example.order.domain.OrderStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class OrderStatusTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getCode());
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private OrderStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }

        try {
            return OrderStatus.fromCode(code);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                    "Unsupported order status code from database",
                    exception);
        }
    }
}
```

The handler holds no per-call data in fields and has no request-mutable state. One instance can be reused by MyBatis across many binds and reads.

### 3.1 Role of Each Method

| Method | What is it used for? |
|---|---|
| `setNonNullParameter` | Writes a non-null Java value into a `PreparedStatement` |
| `getNullableResult(ResultSet, String)` | Reads a column by label or name |
| `getNullableResult(ResultSet, int)` | Reads a column by position |
| `getNullableResult(CallableStatement, int)` | Reads a value from a callable statement, such as a suitable output parameter |

Do not implement only one read path and return null in the others. Different mapping styles or statement types can invoke other overloads and cause hard-to-spot bugs.

### 3.2 Why `wasNull` Is Not Needed After `getString`?

`ResultSet.getString` returns null when the SQL value is `NULL`, so the `decode` helper distinguishes that case directly.

With primitive JDBC getters such as `getInt`, SQL `NULL` may initially be represented as 0. A handler reading numbers must check `wasNull()` or use an appropriate reading mechanism so null is not confused with a valid 0.

Null-handling rules depend on the chosen JDBC API; not every handler can copy the exact same read pattern.

### 3.3 `includeNullJdbcType` Does Not Mean "Accept Null Values"

`@MappedTypes` describes the Java type handled. `@MappedJdbcTypes` describes the associated JDBC type when registering.

`includeNullJdbcType=true` allows registering the handler even when handler selection does not specify a concrete `JdbcType`. It is useful for certain result-mapping resolution paths.

The word `null` in this attribute refers to the JDBC type lookup key, not SQL `NULL` values. How null values are read and written is still determined by the handler, base class, and binding configuration.

## 4. Choosing Behavior for Unrecognized Codes

In this exercise, code `X` raises an error instead of becoming `NEW` or null.

The reason is that the three statuses have distinct meanings. If unrecognized data is encountered and the handler silently assigns a valid status, the business layer could make wrong decisions without knowing conversion failed.

Other options may fit a different domain:

- An explicit `UNKNOWN` value handled everywhere.
- A value object preserving the unrecognized code for pass-through or display per policy.
- A compatibility mechanism reading both old and new codes during migration.

Do not pick a fallback merely to make exceptions disappear. The rule for unknown values must be part of the business and version-compatibility contract.

Read errors from `BaseTypeHandler` may be wrapped by MyBatis into `ResultMapException` or another integration exception. When diagnosing, inspect the inner cause to distinguish invalid code data from column-access errors.

## 5. Preparing the Table and Domain Object

Sample schema:

```sql
CREATE TABLE order_ticket (
    id BIGINT PRIMARY KEY,
    status_code VARCHAR(1),
    CHECK (status_code IS NULL OR status_code IN ('N', 'P', 'C'))
);
```

The column is nullable so the exercise also tests the null branch. If business rules require it, add `NOT NULL` and corresponding input validation rather than altering the handler to hide null.

Using `VARCHAR(1)` keeps the code representation contract clear in the example. If the schema uses `CHAR` or a database-specific type, verify padding, collation, and how the driver returns values rather than trimming everything blindly.

Domain object:

```java
package example.order.domain;

public class Ticket {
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

The domain uses `OrderStatus`, avoiding forcing services to pass `"P"` strings or compare database codes in multiple places. Storage representation conversion is centralized in the handler.

## 6. Attaching the Handler Explicitly in Mapper XML

Mapper:

```java
package example.order.persistence;

import java.util.List;

import example.order.domain.OrderStatus;
import example.order.domain.Ticket;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface TicketMapper {
    void insert(Ticket ticket);

    Ticket findById(@Param("ticketId") long ticketId);

    List<Ticket> findByStatus(@Param("status") OrderStatus status);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.order.persistence.TicketMapper">

    <resultMap id="ticketMap" type="example.order.domain.Ticket">
        <id property="id" column="id"/>
        <result property="status"
                column="status_code"
                javaType="example.order.domain.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="example.order.mybatis.OrderStatusTypeHandler"/>
    </resultMap>

    <insert id="insert">
        INSERT INTO order_ticket (id, status_code)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{status,javaType=example.order.domain.OrderStatus,jdbcType=VARCHAR,typeHandler=example.order.mybatis.OrderStatusTypeHandler}
        )
    </insert>

    <select id="findById"
            resultMap="ticketMap"
            useCache="false">
        SELECT id, status_code
        FROM order_ticket
        WHERE id = #{ticketId,jdbcType=BIGINT}
    </select>

    <select id="findByStatus"
            resultMap="ticketMap"
            useCache="false">
        SELECT id, status_code
        FROM order_ticket
        WHERE
        <choose>
            <when test="status != null">
                status_code = #{status,javaType=example.order.domain.OrderStatus,jdbcType=VARCHAR,typeHandler=example.order.mybatis.OrderStatusTypeHandler}
            </when>
            <otherwise>
                status_code IS NULL
            </otherwise>
        </choose>
        ORDER BY id
    </select>

</mapper>
```

Explicit attachment is useful when you want to see exactly which columns use the handler. It also prevents the exercise from depending on whether package scanning has registered the handler yet.

`insert` takes a POJO without `@Param`, so the `id` and `status` properties sit at the root. The other two methods have explicit parameter names via `@Param`.

### Why Does the Null Query Use IS NULL?

Even when the handler binds null with the right type, `status_code = NULL` does not mean finding rows with a null column in SQL.

`findByStatus(null)` in this exercise is defined as finding tickets without a status, so the XML chooses `IS NULL`. If the domain does not permit that kind of lookup, the service should reject null instead of using this branch.

This is query logic, distinct from the handler's type conversion logic.

## 7. Automatic Registration When the Handler Is Type-Wide Convention

If every mapping of `OrderStatus` uses this code set, it can be registered in the registry rather than repeating `typeHandler` everywhere.

With MyBatis Spring Boot Starter:

```yaml
mybatis:
  mapper-locations: classpath:/mappers/*.xml
  type-handlers-package: example.order.mybatis
```

With MyBatis XML configuration:

```xml
<typeHandlers>
    <typeHandler handler="example.order.mybatis.OrderStatusTypeHandler"/>
</typeHandlers>
```

These are two configuration styles depending on integration mechanism, not a requirement to use both at once.

The `@MappedTypes` and `@MappedJdbcTypes` annotations only describe the registration; they do not automatically make every factory discover the handler without the corresponding scan or registration step.

Once properly registered, mappings can be written more concisely:

```xml
<result property="status"
        column="status_code"
        javaType="example.order.domain.OrderStatus"
        jdbcType="VARCHAR"/>
```

```xml
#{status,javaType=example.order.domain.OrderStatus,jdbcType=VARCHAR}
```

When shortening, keep integration tests verifying that the registry actually picks the desired handler. With multiple `SqlSessionFactory` instances, verify each factory that needs to use it.

### When Not to Register Too Broadly

If the same Java type is stored differently across different columns, global registration may pick the wrong representation. In that case, use explicit mappings or split business types for distinct contracts.

Do not replace the application-wide `defaultEnumTypeHandler` with a handler that only understands `OrderStatus` expecting all enums to automatically use the right codes. Other enums may have completely different structures and policies.

This handler also does not alter JSON serialization or how controllers convert HTTP strings into enums. Those are separate conversion mechanisms that must be configured independently if the API contract requires it.

## 8. Unit-Testing the Handler in Isolation

Example with JUnit 5 and Mockito:

```java
package example.order.mybatis;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;

import example.order.domain.OrderStatus;
import org.apache.ibatis.executor.result.ResultMapException;
import org.apache.ibatis.type.JdbcType;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

class OrderStatusTypeHandlerTest {

    private final OrderStatusTypeHandler handler =
            new OrderStatusTypeHandler();

    @Test
    void writesBusinessCode() throws SQLException {
        PreparedStatement statement = mock(PreparedStatement.class);

        handler.setParameter(
                statement, 1, OrderStatus.PAID, JdbcType.VARCHAR);

        verify(statement).setString(1, "P");
        verifyNoMoreInteractions(statement);
    }

    @Test
    void writesSqlNullWithDeclaredJdbcType() throws SQLException {
        PreparedStatement statement = mock(PreparedStatement.class);

        handler.setParameter(statement, 1, null, JdbcType.VARCHAR);

        verify(statement).setNull(1, Types.VARCHAR);
        verifyNoMoreInteractions(statement);
    }

    @Test
    void readsThroughAllJdbcOverloads() throws SQLException {
        ResultSet resultSet = mock(ResultSet.class);
        CallableStatement callable = mock(CallableStatement.class);
        when(resultSet.getString("status_code")).thenReturn("N");
        when(resultSet.getString(2)).thenReturn("P");
        when(callable.getString(3)).thenReturn("C");

        assertEquals(
                OrderStatus.NEW,
                handler.getResult(resultSet, "status_code"));
        assertEquals(
                OrderStatus.PAID,
                handler.getResult(resultSet, 2));
        assertEquals(
                OrderStatus.CANCELLED,
                handler.getResult(callable, 3));
    }

    @Test
    void preservesSqlNullOnRead() throws SQLException {
        ResultSet resultSet = mock(ResultSet.class);
        when(resultSet.getString("status_code")).thenReturn(null);

        assertNull(handler.getResult(resultSet, "status_code"));
    }

    @Test
    void rejectsUnknownCode() throws SQLException {
        ResultSet resultSet = mock(ResultSet.class);
        when(resultSet.getString("status_code")).thenReturn("X");

        assertThrows(
                ResultMapException.class,
                () -> handler.getResult(resultSet, "status_code"));
    }
}
```

The tests call `BaseTypeHandler`'s `setParameter` and `getResult` APIs, so they verify both the null branch and how the base class wraps read errors, rather than just calling the `decode` helper.

Additional domain cases to test:

```text
fromCode("N") -> NEW
fromCode("P") -> PAID
fromCode("C") -> CANCELLED
fromCode("n") -> rejected per case-sensitive contract
fromCode("")  -> rejected
fromCode(null) -> rejected at domain API; handler handles SQL NULL separately
```

You do not need a test expecting an invalid code to be inserted into a table protected by a check constraint. The handler must still detect out-of-contract data because it may encounter legacy schemas, old data, or a schema version where codes were expanded before the reader was updated.

## 9. Round-Trip Testing Through the Real Mapper

Isolated tests do not verify XML, the registry, column types, or the driver. Integration tests with the real mapper must be added.

Example using MyBatis Spring Boot Test and a test datasource. The XML above must be on a resource path loaded by the configuration:

```java
package example.order.persistence;

import javax.sql.DataSource;

import example.order.domain.OrderStatus;
import example.order.domain.Ticket;
import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

@MybatisTest
@Sql(statements = {
    "CREATE TABLE order_ticket ("
        + "id BIGINT PRIMARY KEY, "
        + "status_code VARCHAR(1), "
        + "CHECK (status_code IS NULL "
        + "OR status_code IN ('N', 'P', 'C')))"
})
class TicketMapperTest {

    @Autowired
    private TicketMapper mapper;

    @Autowired
    private DataSource dataSource;

    @Test
    void storesCodesAndReadsDomainValues() {
        JdbcTemplate jdbc = new JdbcTemplate(dataSource);

        Ticket first = new Ticket();
        first.setId(1L);
        first.setStatus(OrderStatus.NEW);
        mapper.insert(first);

        assertEquals(
                "N",
                jdbc.queryForObject(
                        "SELECT status_code FROM order_ticket WHERE id = ?",
                        String.class,
                        1L));
        assertEquals(OrderStatus.NEW, mapper.findById(1L).getStatus());

        Ticket second = new Ticket();
        second.setId(2L);
        second.setStatus(null);
        mapper.insert(second);

        assertNull(jdbc.queryForObject(
                "SELECT status_code FROM order_ticket WHERE id = ?",
                String.class,
                2L));
        assertNull(mapper.findById(2L).getStatus());

        assertEquals(1L,
                mapper.findByStatus(OrderStatus.NEW).get(0).getId().longValue());
        assertEquals(2L,
                mapper.findByStatus(null).get(0).getId().longValue());
    }
}
```

The example assumes a clean test schema and scanned mapper package. If the project already creates schemas via migrations, use fixtures under that mechanism instead of recreating tables in the test.

`JdbcTemplate` uses the same datasource and Spring test transaction mechanism. Reading the column via JDBC confirms the database actually stored `N`, rather than only testing a round trip that could be consistently wrong in both directions.

Add list-size assertions when expanding fixtures so tests do not accidentally overlook unwanted rows.

With the production driver, run additional tests for null binding and code reading against the target database/driver itself. Embedded databases are useful for fast feedback but do not replace verifying engine-specific types and JDBC behavior.

## 10. At Which Layer Is Null Handled?

On the normal binding path:

```text
Mapper retrieves the status value.
If the value is null and the mapping lacks jdbcType, MyBatis uses jdbcTypeForNull.
BaseTypeHandler handles the null branch with the received JDBC type.
setNonNullParameter is only invoked when the value is non-null.
```

In this exercise's XML, `jdbcType=VARCHAR` is declared at the placeholder. Therefore Java null is bound with the column's proper type without relying on a generic fallback.

Adding null logic only inside `setNonNullParameter` has no effect on the null branch handled by the base class. This is why tests should go through `setParameter`.

On the read path, the `decode` helper receives null from `getString` and returns Java null. The handler does not decide whether the domain permits a missing status; requiredness belongs to the operation contract and schema.

## 11. Compatibility When the Code Set Changes

Suppose a new release adds a status with code `R`. Even though the column remains `VARCHAR(1)`, the old reader in this exercise will reject that code.

A rollout path to consider:

1. Expand the schema or constraint if needed.
2. Deploy readers capable of understanding the new code and handling it properly in business logic.
3. Only enable writers producing the new code after all required readers are compatible.
4. Update tests for both legacy and new data.

If renaming an existing code, define which representations can be read during transition and which canonical representation will be written. Supporting two input codes does not mean the two codes represent two distinct statuses.

Do not change a code in the enum and expect old data to update itself. A `TypeHandler` is a converter at the JDBC boundary; it does not run migrations on already-stored records.

If codes expand frequently through configuration data, a value object holding an explicit code may fit better than an enum. You still need to specify validation, unknown codes, and where meanings are looked up; do not issue a separate reference query each time the handler reads a row, as that can create an N+1 problem.

## 12. Keeping the Handler Small with a Single Responsibility

The handler should perform representation conversion:

```text
OrderStatus <-> JDBC code
```

Do not place inside a handler:

- External API calls to look up statuses.
- Opening additional sessions or transactions.
- Updating other tables while reading data.
- Enforcing user permissions or business state transitions.
- Holding current-call data in shared fields.

Doing those things makes a mapping step that can run for every row unpredictable in performance and side effects.

A handler can be instantiated and managed by MyBatis according to the chosen registration mechanism. The example in this exercise has no external dependencies, so it does not depend on whether that mechanism performs Spring dependency injection.

## 13. Common Bugs and How to Isolate Them

| Symptom | What to check |
|---|---|
| Database stores `NEW` instead of `N` | Name-based enum handler is still chosen or custom handler was not attached |
| Cannot read code `P` | Did resultMap/registry pick the right handler and Java type? |
| Writing null throws JDBC error | Does placeholder have `jdbcType=VARCHAR` and does the driver accept that bind type? |
| Null turns into a concrete status | Is there a domain or handler fallback erasing null semantics? |
| Only some queries read wrong | Do read overloads, aliases, or mappings of that statement differ? |
| Annotated yet handler does not run | Does package scan or registration apply to the right factory? |
| Column returns string with spaces | Do column type, padding, data, and normalization contract match? |
| New release breaks old reader | Did a writer start emitting a code outside what old readers support? |
| Another enum starts failing | Is the handler registration scope or default enum handler too broad? |

When completing this exercise, you must demonstrate three things: Java writes the exact database code, the database code reads back into the right business value, and out-of-contract representations are never silently coerced into valid data. A small, properly scoped `TypeHandler` with two-way tests keeps conversion logic consistent without repeating code-handling across SQL or domain layers.
