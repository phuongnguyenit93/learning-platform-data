# Role of TypeHandler When Writing Parameters and Reading Results

In MyBatis, a Java property and a database column do not always share the same representation. A `BigDecimal` needs to be passed using the JDBC mechanism appropriate for decimals; an enum may be stored as a code; a small object may be represented inside a string column.

`TypeHandler` is the component that sits at that boundary. It defines how MyBatis passes a Java value into a JDBC statement and how it reads a JDBC value back into Java.

In the **TypeHandler** chapter of the **MYBATIS** module, understanding this bidirectional role helps you write SQL proactively while keeping data mapping consistent. TypeHandler handles the representation of a value; SQL structure, data relationships, and business logic still have their own responsible components.

## 1. Two Conversion Directions

```text
Parameter direction
Java value
    -> TypeHandler
    -> PreparedStatement
    -> Database

Result direction
Column in ResultSet or OUT parameter
    -> TypeHandler
    -> Java value
    -> Mapper property or result
```

### Parameter write direction

A Mapper has:

```xml
WHERE total >= #{minTotal}
```

If `minTotal` is a `BigDecimal`, MyBatis selects the appropriate handler to bind the value to the JDBC placeholder.

Conceptually:

```java
preparedStatement.setBigDecimal(parameterIndex, minTotal);
```

The application does not need to call this JDBC method manually when using a Mapper, but selecting the corresponding operation is the handler's responsibility.

"Writing parameters" does not only happen with INSERT or UPDATE. A SELECT with `WHERE id = #{id}` also needs to bind values before execution.

### Result read direction

When reading column `total` into a `BigDecimal total` property, the handler uses the appropriate JDBC operation, for example:

```java
BigDecimal value = resultSet.getBigDecimal("total");
```

The returned value is then used by MyBatis during object mapping.

Both directions must follow the same data contract. If you write an enum as the code `"P"` but read it using a rule that expects the enum name `"PAID"`, the SQL may succeed while the mapping still fails.

## 2. How Does TypeHandler Differ from resultMap?

Consider:

```xml
<resultMap id="orderResult"
           type="com.example.order.OrderRecord">
    <id property="id" column="id"/>
    <result property="status" column="status_code"/>
</resultMap>
```

`resultMap` states that:

```text
column status_code -> property status
```

TypeHandler states that:

```text
JDBC value "P" -> Java value OrderStatus.PAID
```

| Component | Responsibility |
| --- | --- |
| SQL | Select columns, filter rows, JOIN, update data. |
| `#{...}` | Declare the position and parameter information to bind. |
| `resultMap` | Associate result columns with properties or constructor arguments. |
| TypeHandler | Convert the representation of each value at the JDBC boundary. |
| Service | Validate and execute business rules. |

A TypeHandler cannot fix a `resultMap` pointing to the wrong column name. Conversely, a `resultMap` with the right column is not enough if the value conversion rule is wrong.

Nor is a handler the place to load customer relationships, group multiple rows into a collection, or execute an additional query to complete an object.

## 3. Core Methods of TypeHandler

The `TypeHandler<T>` interface expresses both directions through method groups:

```java
void setParameter(
    PreparedStatement ps,
    int index,
    T parameter,
    JdbcType jdbcType
) throws SQLException;

T getResult(
    ResultSet rs,
    String columnName
) throws SQLException;

T getResult(
    ResultSet rs,
    int columnIndex
) throws SQLException;

T getResult(
    CallableStatement cs,
    int columnIndex
) throws SQLException;
```

Meaning:

- `setParameter` writes a value into a 1-based placeholder index.
- The two `ResultSet` read variants support reading by column label or column index.
- The `CallableStatement` variant serves reading values from output parameters of stored procedure calls.

In many applications, custom handlers extend `BaseTypeHandler<T>` to use MyBatis's shared handling logic.

In that case, you need to implement:

```java
setNonNullParameter(...)
getNullableResult(ResultSet, String)
getNullableResult(ResultSet, int)
getNullableResult(CallableStatement, int)
```

Do not just implement the read-by-column-name method and neglect the other variants. They are access paths belonging to the same conversion contract.

## 4. Built-in Handlers and Custom Handlers

MyBatis includes many handlers for common types such as String, numeric types, Boolean, binary data, temporal types, and enums. There is no need to write a new handler for every field.

A custom handler is useful when the application's representation differs from the default representation, for example:

| Java Type | Storage Representation | Conversion Need |
| --- | --- | --- |
| Business enum | Short VARCHAR code | Stable code instead of enum name or ordinal. |
| A dedicated identifier type | String or number | Wrap and unwrap the underlying value. |
| A small object | A JSON column | Encode and decode according to a defined schema. |
| Business boolean | Y/N character in legacy systems | Convert according to column convention. |

Just because the database can implicitly cast types does not mean you should rely entirely on implicit casting. An explicit contract catches errors early and makes behavior less driver-dependent.

On the other hand, custom handlers should only be used when there is a specific need. Overriding a global handler for a very common Java type can unexpectedly alter many columns.

## 5. Example: Enum Stored by Code

Suppose the `status_code` column stores the codes:

| Code in Database | Java Enum |
| --- | --- |
| `N` | `NEW` |
| `P` | `PAID` |
| `C` | `CANCELLED` |

Enum:

```java
package com.example.order;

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
}
```

If you use the enum name representation, the value would be `"PAID"`, not `"P"`. If you use the enum ordinal, the value would be a number depending on declaration order.

With the schema above, a dedicated encoding and decoding rule is needed.

### Bidirectional handler

```java
package com.example.persistence.type;

import com.example.order.OrderStatus;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class OrderStatusCodeTypeHandler
        extends BaseTypeHandler<OrderStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {

        ps.setString(index, parameter.getCode());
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

    private OrderStatus decode(String code)
            throws SQLException {

        if (code == null) {
            return null;
        }

        for (OrderStatus status : OrderStatus.values()) {
            if (status.getCode().equals(code)) {
                return status;
            }
        }

        throw new SQLException(
            "Unknown order status code: " + code
        );
    }
}
```

Choices in the example:

- The write direction uses `setString` because the column stores a string code.
- The read direction uses `getString` and then decodes.
- SQL NULL is converted to Java `null`.
- An unsupported code raises an error rather than silently turning into another valid status.

If the system needs an enum value such as `UNKNOWN` for data compatibility, that must be an intentional policy. Do not default unknown data to `NEW`, as that loses information and can alter business logic.

## 6. Explicitly Selecting a Handler on Parameters and Results

To make the exact scope of use visible, you can specify the handler at each location.

### Java Mapper

```java
public interface OrderMapper {
    int updateStatus(
        @Param("id") long id,
        @Param("status") OrderStatus status
    );

    OrderRecord findById(@Param("id") long id);
}
```

`OrderRecord` is a JavaBean with `Long id` and `OrderStatus status`.

### Mapper XML

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderResult"
               type="com.example.order.OrderRecord">
        <id property="id" column="id"/>

        <result property="status"
                column="status_code"
                javaType="com.example.order.OrderStatus"
                jdbcType="VARCHAR"
                typeHandler="com.example.persistence.type.OrderStatusCodeTypeHandler"/>
    </resultMap>

    <update id="updateStatus">
        UPDATE orders
        SET status_code =
            #{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
        WHERE id = #{id}
    </update>

    <select id="findById"
            resultMap="orderResult">
        SELECT id, status_code
        FROM orders
        WHERE id = #{id}
    </select>

</mapper>
```

With:

```java
mapper.updateStatus(100L, OrderStatus.PAID);
```

the JDBC value for `status_code` is `"P"`.

When reading a row with `status_code="P"`, the Java property receives `OrderStatus.PAID`.

### Configuring one direction does not automatically configure the other

Declaring a handler only at:

```xml
#{status,typeHandler=...}
```

does not mean every `resultMap` reading that enum automatically uses the same handler.

Similarly, specifying a handler in a `<result>` does not make every enum parameter in other statements use that handler.

The `...` snippet above only illustrates the configuration position; in actual use, a valid handler class name is required.

You can register a handler in the registry so multiple places share it by data type, but the registration scope must be clearly designed. Explicit specification in the example avoids affecting enum columns with different storage contracts.

## 7. What Information Does MyBatis Rely On to Choose a Handler?

Handler selection depends on the information at the mapping site. Key sources include:

| Information | Role |
| --- | --- |
| Java type | Type of parameter, property, or result to produce. |
| JDBC type | JDBC type declared or determined when appropriate information is available. |
| Explicit handler | Selects a specific handler class for a particular location. |
| Registry in Configuration | Provides handlers registered for corresponding types. |
| Metadata and runtime value | Can participate in determining handling when static information is insufficient. |

Do not assume MyBatis merely looks at column name `status_code` and infers that `"P"` means `PAID`.

Column name, property name, and encoding rule are three separate pieces of information.

### javaType, jdbcType, and typeHandler

```xml
<result property="status"
        column="status_code"
        javaType="com.example.order.OrderStatus"
        jdbcType="VARCHAR"
        typeHandler="com.example.persistence.type.OrderStatusCodeTypeHandler"/>
```

- `javaType` describes the Java type of the value to be mapped.
- `jdbcType` supplies JDBC type information.
- `typeHandler` specifies the conversion rule.

Declaring `jdbcType=VARCHAR` does not write an enum decoding algorithm for you. Nor does it alter the schema or insert a CAST into the SQL.

If the handler calls `setString`, the write behavior still follows the handler's code. Do not declare an incompatible JDBC type and expect MyBatis to resolve every mismatch automatically.

## 8. Null in the Parameter Direction

When extending `BaseTypeHandler`, the `setNonNullParameter` method is used for non-`null` values.

For `null` values, the shared handling uses the JDBC mechanism to set SQL NULL. Therefore, writing logic inside `setNonNullParameter` is not the way to handle Java `null` parameters.

Declaring:

```xml
#{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
```

provides a clear JDBC type when SQL NULL needs to be bound.

If omitted, configurations such as `jdbcTypeForNull` and driver behavior can affect how binding works. Some drivers require appropriate type information for `null` parameters.

Three questions must be separated:

1. Does business logic allow a missing status?
2. Does the column allow SQL NULL?
3. What type does JDBC need to bind a NULL value?

TypeHandler does not decide on its own that a required field is allowed to be missing. If status is required, the service must validate it before execution.

Nor should you convert Java `null` to the string `"null"`, an empty string, or a default code if the schema and business logic do not specify that. Those values differ from SQL NULL.

## 9. Null in the Result Direction

A JDBC getter returning a primitive type may not distinguish a default value from SQL NULL without an extra check.

For example, reading a numeric column into `Integer`:

```java
int value = rs.getInt(columnName);

if (rs.wasNull()) {
    return null;
}

return value;
```

`wasNull()` must be checked for the most recent read; it is not a row-wide flag.

In the enum handler above:

```java
String code = rs.getString(columnName);
```

`getString` returns `null` for SQL NULL, so the `decode` helper can handle it directly.

When writing `getNullableResult` methods, the handler must ensure it distinguishes SQL NULL correctly according to the JDBC getter being used. Do not assume the base class automatically adds a `wasNull()` check for every implementation.

### Primitive types in Java objects

An `int` or `boolean` property cannot represent Java `null`. If the column is nullable, consider a wrapper type or a different contract.

Whether the handler returns `null` and whether MyBatis invokes the setter with `null` also involves the mapping process and its configuration. The handler alone does not dictate the entire final state of the JavaBean.

Therefore, verify both the value returned by the handler and the actual object produced by the Mapper.

## 10. Handlers Should Be Small and Stateless Per Request

A handler can be configured and reused across multiple statements, calls, or threads. The implementation should be safe for shared use.

Do:

- Keep conversion rules clear and stable.
- Use local variables for data of the current call.
- Report meaningful errors when data is invalid.
- Keep null policy consistent across read methods.
- Only use the passed-in JDBC resources within your scope of responsibility.

Avoid:

- Storing "the value just read" in a handler field.
- Storing the current tenant or user in a mutable field.
- Calling another Mapper, external service, or another query.
- Committing or rolling back transactions.
- Closing a `ResultSet`, `PreparedStatement`, or `Connection` managed by MyBatis.
- Using stateful shared formatting utilities without thread-safety handling.

A handler is a value converter, not a service and not a resource coordinator.

## 11. Limitations of TypeHandler

### Does not replace relationship mapping

A `Customer customer` property populated from multiple JOIN columns typically needs an appropriate `resultMap` or constructor mapping. TypeHandler is not a general mechanism for aggregating arbitrary multiple columns and multiple rows into an object graph.

An object encoded entirely inside a single JSON column is a different case: a handler can handle the representation of that single column value.

### Does not alter SQL on its own

A handler does not decide to add WHERE, JOIN, or ORDER BY. It receives the JDBC parameter position to write or the column position to read.

If the SQL statement points to the wrong column, the handler should not try to execute extra queries to fix the context.

### Does not run on every property access

After the result has been mapped, calling a getter on the Java object does not mean the handler converts the value again.

If the result is served from a cache, the execution path may also skip reading the `ResultSet` again. Do not put business side effects inside a handler expecting them to run every time the application "reads" an object.

### Does not replace HTTP serializers

The rule for converting an enum to JSON for an API is a separate boundary. A handler storing an enum as code `"P"` does not dictate that the HTTP response must use that same code.

Different contracts may be needed for storage and API communication, provided they are clearly designed.

## 12. Verifying Both Writes and Reads

A round-trip test typically does:

```text
Java PAID -> write -> read -> Java PAID
```

This is useful, but not enough. If both write and read directions apply the same wrong rule, the test can still complete a full cycle without detecting that the storage contract is misaligned.

Verify independently:

| Scenario | What to Confirm |
| --- | --- |
| Write `PAID` | The column actually contains `P`, not `PAID` or an ordinal. |
| Existing data is `C` | Read as `CANCELLED`. |
| SQL NULL is allowed | Read as `null`, written as SQL NULL. |
| Unsupported code | Produces an error or fallback value per explicit policy. |
| Read via different JDBC paths | All handler methods follow the same rule. |
| Other columns with different contracts | Not altered by an overly broad handler registration. |
| SELECT condition using enum | Filter values are also encoded properly, not only UPDATE. |

You can inspect the column value using a plain JDBC query that does not use the handler under test, and prepare input data directly with known codes.

Testing against an actual database and driver also helps uncover differences in NULL handling, column types, string length limits, or JDBC type support.

When verifying the read direction, ensure the test case actually reads from the database if the goal is to test `ResultSet` conversion, rather than accidentally receiving a cached result.

## 13. Diagnosing Errors at the Right Boundary

| Symptom | Where to Inspect |
| --- | --- |
| Error before SQL executes when binding parameters | Write-direction handler, JDBC type, null value, and JDBC setter. |
| SQL runs but result mapping fails | Read-direction handler, column label, and actual data. |
| Enum code written correctly but reading fails | Read direction does not use the same handler, or code is unsupported. |
| NULL value unexpectedly becomes 0 or false | Primitive getter, `wasNull`, and Java property type. |
| Handler is written properly but not used | Mapping configuration or registry registration scope. |
| Changing a handler alters behavior of many columns | Registration too broad for the same Java type. |
| One query reads properly, another fails | The two statements have different metadata or mappings. |
| Error only appears with the real driver | NULL binding method, JDBC type, or inappropriate JDBC method. |

MyBatis may wrap JDBC errors or conversion errors with mapping-layer exceptions. When diagnosing, inspect the statement, parameter or column name, and root cause rather than looking only at the outermost message.

TypeHandler keeps a value carrying the same meaning across the Java and JDBC boundary. Choosing the right handler for both parameters and results, handling null intentionally, and verifying the storage representation allow a MyBatis application to write SQL proactively while preserving consistent data.
