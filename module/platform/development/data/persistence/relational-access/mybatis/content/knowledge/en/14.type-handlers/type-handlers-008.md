# Writing Custom TypeHandlers with BaseTypeHandler

A legacy database might store order statuses as codes `N`, `P`, `C` while Java code uses an enum `CREATED`, `PAID`, `CANCELLED`. Name-based enum handlers do not automatically know that `P` corresponds to `PAID`. The application needs a custom conversion rule applied consistently to both parameters and results.

In the **TypeHandler** chapter of MYBATIS, `BaseTypeHandler<T>` is the usual base class for implementing that conversion at the JDBC boundary. MyBatis remains responsible for Mappers, `SqlSession`, dynamic SQL, and `resultMap`; the handler focuses on writing a Java value to a parameter and reading a JDBC value back into the corresponding Java type.

This lesson implements a complete handler for a stable-code enum, configures the mapper, and explains NULL policy, conversion errors, and registration scope. SQL examples use PostgreSQL with a standard `VARCHAR` column.

## 1. When Is a Custom Handler Needed?

A custom handler fits when a type or storage convention needs conversion different from built-in handlers, such as:

- An enum using custom business codes instead of `name()` or `ordinal()`.
- A value object stored in a single column with a defined representation.
- Legacy data requiring explicit decoding rules.
- A JDBC driver–specific data type requiring custom read or write calls.

You do not need to write a handler merely to map column `status_code` to property `status`. Name mapping belongs to `resultMap`; value mapping from `N` to `CREATED` is the handler's conversion role.

Nor should a handler become the place to check permissions, open a new `SqlSession`, or decide whether a transaction commits or rolls back. Those responsibilities belong to the appropriate processing layer.

## 2. Define the Contract Before Writing the Class

Contract chosen for the example:

| Java Value | String Stored in Column |
|---|---|
| `OrderStatus.CREATED` | `N` |
| `OrderStatus.PAID` | `P` |
| `OrderStatus.CANCELLED` | `C` |
| NULL | SQL NULL if schema allows |

Additional rules:

- Codes match exactly; do not auto-trim or change case.
- Empty strings and unknown codes are invalid data.
- Never silently convert invalid data to NULL or a default status.
- All three JDBC read paths must share the same decoding policy.
- Each enum constant has a distinct code so bidirectional conversion is unambiguous.

The two directions can be described as:

```text
OrderStatus.PAID
    → encode
    → "P"
    → PreparedStatement
    → VARCHAR column

VARCHAR column
    → ResultSet or CallableStatement
    → "P"
    → decode
    → OrderStatus.PAID
```

Property to uphold for valid values:

```text
decode(encode(value)) = value
```

If the policy includes normalization, you must also define which representation is the canonical one written back.

## 3. Create the Enum with Storage Codes

```java
package example.orders;

public enum OrderStatus {
    CREATED("N"),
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
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException(
            "Unrecognized status code: " + code
        );
    }
}
```

The `fromCode` function resolves the code–enum relationship independently of JDBC. The handler handles SQL NULL before invoking this method.

With a larger set of codes, you can use an immutable lookup map and check for duplicate codes during initialization. With three values in this example, a loop keeps the rule easy to read.

The name `PAID` can change in a planned refactor while preserving code `P` if that is the chosen contract. However, changing code `P` itself is a data change requiring coordination with all readers and writers.

## 4. The Four Methods of BaseTypeHandler

When extending `BaseTypeHandler<OrderStatus>`, you must implement:

| Method | Context |
|---|---|
| `setNonNullParameter` | Writes a non-NULL Java value into `PreparedStatement` |
| `getNullableResult(ResultSet, String)` | Reads by column name or label |
| `getNullableResult(ResultSet, int)` | Reads by column position |
| `getNullableResult(CallableStatement, int)` | Reads an output parameter of `CallableStatement` |

The name `getNullableResult` reminds you that read paths must have a policy for SQL NULL data. Do not implement only the column-name method while leaving the others returning NULL or throwing unsupported errors if the handler is meant for general use.

`BaseTypeHandler` provides the invocation skeleton and NULL parameter handling per the `TypeHandler` mechanism. The actual value conversion stays in the application's implementation.

## 5. Complete Handler

```java
package example.mybatis;

import example.orders.OrderStatus;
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
public class OrderStatusCodeTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int parameterIndex,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        ps.setString(parameterIndex, parameter.getCode());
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

    private OrderStatus decode(String rawCode) throws SQLException {
        if (rawCode == null) {
            return null;
        }

        try {
            return OrderStatus.fromCode(rawCode);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Unable to read order status code: " + rawCode,
                "22000",
                ex
            );
        }
    }
}
```

All three read methods call the same `decode`, so they handle NULL, empty strings, and unknown codes identically. Keeping the rule in one place prevents reading by name from accepting a value while reading by position yields something else.

SQLState `22000` in the example indicates the general data-exception category for conversion errors detected by the handler. The application can pick an appropriate diagnostic policy, but should not mask the root cause by returning an arbitrary default status.

The handler holds no per-request state. It does not store `ResultSet`, `parameterIndex`, or the last value in instance fields.

## 6. What the Base Class Handles vs. What the Handler Must Do

### 6.1. Writing NULL

In standard MyBatis flow, when a Java parameter is NULL, the binding mechanism handles SQL NULL according to the parameter mapping's `JdbcType` or related settings. `setNonNullParameter` is for non-NULL values.

Thus, the handler above does not need to guard against calling `parameter.getCode()` on a NULL parameter. Placeholders will declare `jdbcType=VARCHAR` so the contract is explicit.

This declaration does not grant permission to write NULL into a `NOT NULL` column. Schema and validation still determine which data is accepted.

### 6.2. Reading NULL

`ResultSet.getString(...)` and `CallableStatement.getString(...)` return NULL for SQL NULL, so `decode` checks `rawCode` directly.

If another handler reads using a primitive-returning method, such as `getInt`, `0` can appear for SQL NULL. To tell them apart, check `wasNull` immediately after that read:

```java
int raw = rs.getInt(columnIndex);
if (rs.wasNull()) {
    return null;
}
// Convert raw to target Java type per contract.
```

This illustrates another numeric handler, not an addition to this lesson's string handler. Do not assume `BaseTypeHandler` automatically calls `wasNull` on behalf of every `getNullableResult` implementation.

### 6.3. Closing resources

The handler reads from and writes to the passed-in statement and result set. It does not close those resources because their lifecycle belongs to the JDBC flow managed by MyBatis.

Closing `ResultSet` after reading one column can prevent subsequent properties or rows from being read. Nor does the handler call `commit` or `rollback` on the connection.

## 7. Meaning of Registration Annotations

```java
@MappedTypes(OrderStatus.class)
```

describes the Java type the handler serves when registered through the corresponding mechanism.

```java
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
```

describes the related `JdbcType` keys during registration. `includeNullJdbcType=true` allows additionally registering the case where handler lookup specifies no concrete `JdbcType`.

Point to distinguish:

```text
JdbcType unspecified in handler lookup
    differs from
SQL column value is NULL
```

`includeNullJdbcType` is not a setting allowing a column to accept NULL, nor does it replace `decode(NULL)` logic.

Annotations do not automatically cause any class on the classpath to load into every `SqlSessionFactory`. You need a registration mechanism, package scan, or local selection for MyBatis to actually use the handler.

## 8. Schema and Java Objects of the Example

### 8.1. Table order_record

```sql
CREATE TABLE order_record (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status_code VARCHAR(1),
    total NUMERIC(15, 2) NOT NULL,
    CONSTRAINT ck_order_record_status_code
        CHECK (status_code IN ('N', 'P', 'C'))
);

INSERT INTO order_record (
    order_id, tenant_id, status_code, total
)
VALUES
    (1001, 1, 'N', 250000.00),
    (1002, 1, NULL, 120000.00);
```

`status_code` permits NULL for illustration. If status is mandatory in the domain, add `NOT NULL` and corresponding validation.

`CHECK` protects the table's stored code set in the example. The handler must still handle unknown codes because it may be used with legacy data or another SQL projection bypassing this constraint.

### 8.2. OrderRecord

```java
package example.orders;

import java.math.BigDecimal;

public class OrderRecord {
    private Long id;
    private Long tenantId;
    private OrderStatus status;
    private BigDecimal total;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

Column name `status_code` and property name `status` differ. `resultMap` only maps that name relationship; the handler only maps the code–enum value relationship.

## 9. Selecting the Handler Locally in the Mapper

Interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderRecordMapper {
    int insert(OrderRecord order);

    OrderRecord findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    List<OrderRecord> findByStatus(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status
    );
}
```

XML:

```xml
<mapper namespace="example.orders.OrderRecordMapper">
    <resultMap id="orderRecordMap"
               type="example.orders.OrderRecord"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="status"
                column="status_code"
                javaType="example.orders.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="example.mybatis.OrderStatusCodeTypeHandler"/>
        <result property="total" column="total"/>
    </resultMap>

    <insert id="insert" parameterType="example.orders.OrderRecord">
        INSERT INTO order_record (
            order_id, tenant_id, status_code, total
        )
        VALUES (
            #{id},
            #{tenantId},
            #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR,typeHandler=example.mybatis.OrderStatusCodeTypeHandler},
            #{total,jdbcType=NUMERIC}
        )
    </insert>

    <select id="findById" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status_code, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
          AND order_id = #{id}
    </select>

    <select id="findByStatus" resultMap="orderRecordMap">
        SELECT order_id, tenant_id, status_code, total
        FROM order_record
        WHERE tenant_id = #{tenantId}
        <choose>
            <when test="status == null">
                AND status_code IS NULL
            </when>
            <otherwise>
                AND status_code = #{status,javaType=example.orders.OrderStatus,jdbcType=VARCHAR,typeHandler=example.mybatis.OrderStatusCodeTypeHandler}
            </otherwise>
        </choose>
        ORDER BY order_id
    </select>
</mapper>
```

Local configuration clarifies all three important locations:

- `INSERT` uses the custom code when writing.
- `resultMap` uses the custom code when reading.
- The search condition binds the enum to the same custom code.

If you add the handler only to `resultMap`, `INSERT` or `WHERE` parameters may still be converted by another handler. A bidirectional conversion rule must be applied consistently wherever it is used.

## 10. Writing and Reading Back a Value

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is configured with the mapper registered:

```java
OrderRecord input = new OrderRecord();
input.setId(2001L);
input.setTenantId(1L);
input.setStatus(OrderStatus.PAID);
input.setTotal(new java.math.BigDecimal("350000.00"));

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    int affectedRows = mapper.insert(input);

    if (affectedRows != 1) {
        throw new IllegalStateException("Could not insert order");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderRecordMapper mapper = session.getMapper(OrderRecordMapper.class);
    OrderRecord stored = mapper.findById(1L, 2001L);

    if (stored == null) {
        throw new IllegalStateException("Saved order not found");
    }

    System.out.println(stored.getStatus() == OrderStatus.PAID);
    System.out.println(stored.getStatus().getCode());
}
```

Expected results are `true` and `P`. Direct SQL reading `status_code` of row 2001 should show `P`, not `PAID`.

Using a new session for the read direction observes the committed data per the illustrative flow, rather than merely inspecting the enum value still residing inside the `input` object.

If Spring manages transactions via MyBatis-Spring, service organization may differ from direct `SqlSession` examples. The handler still only converts values on JDBC calls supplied by MyBatis; it never creates extra transactions.

## 11. Registering by Java Type to Reduce Repetition

If every column using `OrderStatus` in a `Configuration` shares the same `N/P/C` representation, you can register the handler by type:

```xml
<typeHandlers>
    <typeHandler javaType="example.orders.OrderStatus"
                 handler="example.mybatis.OrderStatusCodeTypeHandler"/>
</typeHandlers>
```

Or use the handler package-scanning mechanism of the configured integration environment. Annotations on the class supply type/`JdbcType` metadata for the corresponding registration mechanism.

Once properly registered and handler selection is verified, matching mappings may omit repeating `typeHandler` everywhere. However, the main example retains local declarations so the conversion scope stays easy to observe.

### When the same enum has multiple representations

Suppose a new table stores `PAID` by name while a legacy table stores `P`. Registering the `P`-code handler for all `OrderStatus` can affect mappers reading the new table.

In that situation, choose local handlers for special columns and parameters or design distinct Java types matching the different contracts. Do not widen registration scope merely to remove a few repeated configuration attributes.

Each `SqlSessionFactory` has its own `Configuration`. A handler registered on one factory does not appear on another just because they share the same enum class.

## 12. Handling Invalid Codes Without Masking Bad Data

This lesson's handler follows the policy:

| JDBC Value | Result |
|---|---|
| `N` | `CREATED` |
| `P` | `PAID` |
| `C` | `CANCELLED` |
| NULL | Java `null` |
| Empty string | Conversion error |
| `p` | Conversion error per case-sensitivity policy |
| `X` | Conversion error |

An `SQLException` created by `decode` may be wrapped further by MyBatis or the framework as a result-reading error. Keep the root cause intact for diagnosis instead of catching all errors and returning `CREATED` or `null`.

Returning `null` for code `X` conflates two states:

```text
SQL column genuinely has no value
    and
Column contains data that the application does not understand
```

If business rules require reading compatibility across multiple old/new codes, design an explicit lookup table. Do not auto-trim or accept arbitrary lowercase as a blanket measure if doing so hides signs of corrupt data the system needs to detect.

The main table's `CHECK` constraint forbids inserting `X`. An independent test projection can emit an unfamiliar code without altering constraints:

```sql
SELECT
    9999 AS order_id,
    1 AS tenant_id,
    'X' AS status_code,
    0.00 AS total;
```

When mapped through the `resultMap` using the handler, this row serves to observe the unknown-code policy. It is not data permitted to be inserted into the example's business table.

## 13. Handlers Should Be Small and Stateless Per Request

A `TypeHandler` can be reused by MyBatis across many executions. Fields like:

```text
lastValue
currentUserId
currentConnection
lastColumnIndex
```

are inappropriate for holding per-call state on a shared instance.

This lesson's handler holds only conversion behavior and uses local method data. That keeps it independent of request order or column read order.

Things not to put into this handler:

- Querying an extra status table for every cell.
- Sending notifications when reading a particular status.
- Checking whether a user is authorized to change status.
- Retrying an `UPDATE` or controlling transactions.
- Closing statements/result sets provided by MyBatis.

For example, whether `CREATED` may transition to `CANCELLED` is a business rule. The handler only knows `CANCELLED` is represented by `C`.

## 14. Choosing Appropriate JDBC Methods and Column Types

The handler uses `setString` and `getString`, matching this lesson's `VARCHAR` column contract. It is not designed as a handler accepting arbitrary `JdbcType`s.

If the column changes to an integer or a native enum type, review:

- Parameter binding method.
- Type returned by the JDBC driver.
- How SQL NULL is recognized.
- `JdbcType` registration and per-mapping configuration.
- SQL syntax or casting required by the DBMS.

Adding an annotation supporting another `JdbcType` does not turn a `setString`/`getString` body into a valid conversion for every data type.

For single-character codes, `VARCHAR(1)` in the example avoids assumptions about `CHAR` padding. If an actual schema uses `CHAR` and the driver returns trailing spaces differently, establish that data rule before deciding whether to trim.

## 15. Aspects to Verify When Developing a Handler

A custom handler should be checked along meaningful paths:

| Group | What to Verify |
|---|---|
| Encode | Each Java constant produces the right SQL code |
| Decode | Each valid code returns the right enum |
| NULL | Never conflate SQL NULL with empty or unknown codes |
| Three read paths | By name, by position, and `CallableStatement` share one policy |
| Binding | Parameters use the right JDBC method and `JdbcType` |
| Mapper integration | Parameter and result mappings actually select the intended handler |
| Transactions | Conversion errors propagate to the right flow instead of becoming default data |

You can verify code conversion independently of the database, then observe binding and results through a suitable JDBC environment. Checking `OrderStatus.fromCode` alone does not prove MyBatis registered and chose the handler on a concrete mapper.

If the application actually uses `OUT` parameters, include a test case traversing the `CallableStatement` path; having three identical-looking methods in code does not replace verifying actual usage paths.

## 16. Common Pitfalls

| Symptom | What to Check |
|---|---|
| Table still stores `PAID` instead of `P` | Does the parameter mapping use the new handler or name-based `EnumTypeHandler`? |
| Inserts right code yet read-back fails | Did `resultMap` choose the same decode contract? |
| Searching for `PAID` misses `P` rows | Does the `WHERE` predicate bind the enum using the custom-code handler? |
| NULL becomes a default enum | Are `decode` or object default initializers collapsing states? |
| Read by name works, read by position differs | Do all three overloads call the same conversion helper? |
| Handler has annotations yet is unused | Is the class registered/scanned in the right `Configuration`? |
| Another mapper's behavior changed | Is handler registration scope too broad for that enum? |
| `0` gets confused with NULL in another numeric handler | Is `wasNull` checked after the primitive getter? |
| Subsequent columns fail to read | Is the handler closing `ResultSet`/`statement` itself? |
| Errors vary across concurrent requests | Is per-call state stored in a handler field? |

When diagnosing, trace the full Java type, `JdbcType`, parameter/result mapping, and selected handler class. Seeing a handler class in source code alone does not prove the execution path uses it.

## 17. Practice Exercises

Using the lesson's enum, handler, and mapper:

1. Write a `PAID` order then read it in a new session, reconciling the `P` string in the column with the Java enum.
2. Read the `status_code` NULL record, distinguishing it from unknown codes and empty strings.
3. Call `findByStatus` with `PAID` and with NULL; identify the handler's part versus selecting the `IS NULL` SQL branch.
4. Compare the three `getNullableResult` overloads and explain why sharing `decode` keeps the policy consistent.
5. Observe a projection returning code `X` through `resultMap`, preserving the error cause rather than returning a default value.
6. Design configuration when the same enum appears in two tables with different representations; choose the appropriate registration scope.
7. Analyze a numeric handler using `getInt`, identifying how to preserve the difference between SQL NULL and `0`.
8. List operations that belong in the service layer rather than inside a handler when business logic transitions statuses.

A good `BaseTypeHandler` has a small conversion contract, complete read/write paths, explicit NULL and error handling, and intentional registration scope. When mapper and schema share the same representation, transferring data across JDBC becomes a well-controlled part of a MyBatis application.
