# Designing a TypeHandler for Business-Code Enums

A Java enum can be stored by constant name, declaration order, or a dedicated code. For business data, a dedicated code is often part of the storage contract: `"N10"` represents a new order, `"P20"` represents paid, and `"C90"` represents cancelled.

MyBatis does not automatically infer the relationship between that code and the enum. You need a TypeHandler defining both directions: enum to JDBC value when writing parameters, and column value to enum when reading results.

In the **TypeHandler** chapter of the **MYBATIS** module, this lesson focuses on designing an explicit conversion with policies for null and unknown data while keeping the application scope consistent across Mappers.

## 1. Distinguishing Name, Ordinal, and Business Code

Suppose the enum has:

```java
NEW
PAID
CANCELLED
```

The three representations are:

| Storage Approach | Example for PAID | Characteristics |
| --- | --- | --- |
| Enum name | `PAID` | Couples stored data to the Java constant name. |
| Ordinal | `1` | Couples stored data to zero-based declaration order. |
| Business code | `P20` | Couples stored data to a separately defined value. |

If storing ordinals, inserting or reordering constants can give old data a different meaning.

If storing names, renaming constants can require data-compatibility handling.

A dedicated code decouples the storage contract from constant names and positions. That value holds only when codes are managed stably: do not change codes or arbitrarily reuse an old code for a new meaning.

User-facing display labels should also be kept separate. Labels can be translated or rephrased without changing the storage code.

## 2. Define the Contract Before Writing the Handler

Example code table:

| Java Enum | VARCHAR Code |
| --- | --- |
| `NEW` | `N10` |
| `PAID` | `P20` |
| `CANCELLED` | `C90` |

Decisions to make clear:

- Each code belongs to exactly one enum constant.
- Are codes case-sensitive?
- Is whitespace allowed?
- What does SQL NULL mean?
- Should an unsupported code raise an error or become a fallback value?
- On write, is there only one canonical code per constant?
- Do all columns using this enum type share the same contract?

In this lesson, choose the policy:

```text
Canonical codes: N10, P20, C90
Exact string match
Do not auto-trim or change case
SQL NULL <-> Java null at the conversion layer
Unsupported code -> error
```

Whether a column permits NULL is decided separately in the schema and business rules. A handler can define how null converts even if a specific column is `NOT NULL`.

## 3. Designing the Enum with Reverse Lookup

The enum holds the code in an immutable field and provides a lookup table from code to constant.

```java
package com.example.order;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public enum OrderStatus {
    NEW("N10"),
    PAID("P20"),
    CANCELLED("C90");

    private final String code;

    private static final Map<String, OrderStatus> BY_CODE;

    static {
        Map<String, OrderStatus> valuesByCode = new HashMap<>();

        for (OrderStatus status : values()) {
            if (status.code == null || status.code.isEmpty()) {
                throw new IllegalStateException(
                    "OrderStatus code must not be empty"
                );
            }

            OrderStatus previous =
                valuesByCode.put(status.code, status);

            if (previous != null) {
                throw new IllegalStateException(
                    "Duplicate OrderStatus code: " + status.code
                );
            }
        }

        BY_CODE = Collections.unmodifiableMap(valuesByCode);
    }

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        if (code == null) {
            return null;
        }

        OrderStatus status = BY_CODE.get(code);

        if (status == null) {
            throw new IllegalArgumentException(
                "Unknown OrderStatus code: " + code
            );
        }

        return status;
    }
}
```

### Why check for duplicate codes?

If two constants both share `"P20"`, writing can run yet reading has no unique way to identify which constant was stored.

The lookup table should not silently keep the last entry. The example fails when the enum initializes, catching invalid declarations early.

### Why not use toString?

`toString()` often serves human-readable display or gets customized for logging. Using it as the storage code turns presentation changes into data changes.

A dedicated method such as `getCode()` makes clear this is the storage contract value.

### Why not auto-normalize every input?

Automatically calling `trim()` or changing case can hide non-compliant data. It can also collapse codes meant to be kept distinct.

If a legacy schema uses padded `CHAR` or the system specifies case-insensitive codes, design normalization as an explicit policy and test against the real driver. Do not add it merely to make unfamiliar data "readable."

## 4. Writing the Bidirectional Handler

For a `VARCHAR` column, the handler uses `setString` when writing and `getString` when reading.

```java
package com.example.persistence.type;

import com.example.order.OrderStatus;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public final class OrderStatusCodeTypeHandler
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

        try {
            return OrderStatus.fromCode(code);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Cannot decode OrderStatus from database code: "
                    + code,
                ex
            );
        }
    }
}
```

All three read methods share one helper to avoid policy drift across column-label reads, column-index reads, and `OUT` parameters.

Invalid-code errors become read errors preserving the root cause. MyBatis may wrap them further in mapping exceptions, while retaining the conversion context.

The handler has no per-call mutable fields. The lookup map in the enum is immutable. This design suits handlers reused across multiple statements and threads.

## 5. Null in BaseTypeHandler

`setNonNullParameter` handles non-null parameters only.

When the parameter is Java `null`, `BaseTypeHandler` handles setting SQL NULL through JDBC. Therefore, putting a null check inside `setNonNullParameter` is not where null policy is decided for all cases.

When using:

```xml
#{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
```

the JDBC type is explicitly stated, which is useful when binding SQL NULL.

In the read direction, `getString` returns `null` for SQL NULL, and `fromCode(null)` returns Java `null`.

That does not mean the application must allow missing statuses. If status is required:

- The service rejects missing input.
- The schema can declare `NOT NULL`.
- The handler still maintains a clean null conversion contract.

Do not convert SQL NULL into `NEW` just so objects always have an enum. That turns absent data into a meaningful business state.

## 6. Applying Explicitly on Both Parameters and Results

Suppose the table has column:

```sql
status_code VARCHAR(3) NOT NULL
```

and optionally an appropriate constraint:

```sql
CHECK (status_code IN ('N10', 'P20', 'C90'))
```

Syntax and constraint enforcement follow the actual database. Collation and string comparison rules must also align with the application's code contract.

### Java Mapper

```java
public interface OrderMapper {
    int insert(
        @Param("id") long id,
        @Param("status") OrderStatus status
    );

    OrderRecord findById(@Param("id") long id);

    List<OrderRecord> findByStatus(
        @Param("status") OrderStatus status
    );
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

    <insert id="insert">
        INSERT INTO orders (id, status_code)
        VALUES (
            #{id},
            #{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
        )
    </insert>

    <select id="findById"
            resultMap="orderResult">
        SELECT id, status_code
        FROM orders
        WHERE id = #{id}
    </select>

    <select id="findByStatus"
            resultMap="orderResult">
        SELECT id, status_code
        FROM orders
        WHERE status_code =
            #{status,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.OrderStatusCodeTypeHandler}
        ORDER BY id
    </select>

</mapper>
```

Notice the handler is used in the `SELECT` condition as well. If configured only on `INSERT`, querying by `PAID` might fail to bind `"P20"` as the schema requires.

### One direction does not configure the other

Specifying a handler in `<result>` does not automatically change every `#{status}` across the application.

Likewise, specifying a handler in a placeholder does not make other `resultMap`s read codes with the same rule.

When using explicit configuration, inspect every relevant write path, search predicate, and read path.

## 7. Registering in the Registry When the Contract Is Truly Unified

When every `OrderStatus` value within a `Configuration` uses the same representation, you can register the handler to reduce repetition.

One way is providing metadata on the handler class:

```java
@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class OrderStatusCodeTypeHandler
        extends BaseTypeHandler<OrderStatus> {
    // Keep conversion methods as shown.
}
```

The annotations belong to package `org.apache.ibatis.type`.

Then register through the project's mechanism, such as scanning the handler package in MyBatis configuration:

```xml
<typeHandlers>
    <package name="com.example.persistence.type"/>
</typeHandlers>
```

Annotations do not automatically place the class in the registry if the application never registers or scans it.

`includeNullJdbcType=true` ensures registration metadata also covers handler lookups lacking a specific JDBC type in the mapping context. Still verify actual selection across the application's statements.

### Scope the registration

Never register a custom business-code handler for all `String` or all `Enum` types just to save configuration. That can corrupt unrelated columns.

If one column stores `OrderStatus` as `N10/P20/C90` while another column stores enum names, you need to:

- Specify handlers explicitly per column, or
- Separate type models if they represent distinct contracts.

Having the same Java enum class does not prove every column uses the same storage representation.

## 8. Handling Unsupported Codes

Suppose the database contains:

```text
X99
```

Three common policy groups exist.

### Raise an error

This lesson's handler chooses to raise an error. This fits when an invalid code indicates corrupt data or an app version unable to interpret a status that needs accurate handling.

The strength is not hiding errors. The trade-off is that one row with an unknown code can prevent an entire query from completing.

### Return an UNKNOWN constant

Some read screens may need to keep displaying data with an unrecognized status.

However, an `UNKNOWN` constant by itself does not retain the original code `X99`. If the object is later written back, the unfamiliar code could be overwritten by `UNKNOWN`'s code.

Do not adopt that policy while overlooking data-preservation needs or business action permissions.

### Retain raw code alongside recognized value

If forward compatibility with future codes is required without losing the original code, a value object holding the raw code plus a known status may fit better than a pure enum.

That is a data-model decision to design at the application layer, not a small fallback branch tucked inside a handler.

Whichever option you pick, never silently turn an unknown code into a normal status like `NEW` or `PAID`.

## 9. When Adding or Changing Codes

Adding a new enum constant can affect:

- Data stored in the table.
- `CHECK` constraints or reference tables.
- Application versions accessing data concurrently.
- Background jobs and reports.
- Related API or event contracts.

If a new version begins writing a new code before older versions can read it, older versions may fail.

A compatible rollout must consider ordering:

1. Enable readers to understand new data when needed.
2. Prepare schema or constraints accordingly.
3. Allow write paths to emit the new code.
4. Monitor and retire components still on the old contract.

Exact ordering depends on deployment strategy, yet adding a constant should never be treated as a Java-only edit.

### Accepting old codes while writing the canonical code

During a transition, you may need to decode both old and new codes to the same enum, while writes always emit the canonical code.

That is an intentional many-to-one mapping, distinct from two constants accidentally sharing one code. Declare conversion aliases clearly and plan legacy data cleanup.

Never reuse a retired code for another meaning while historical data still carries that code.

## 10. Numeric Codes Need a Different JDBC Policy

If business codes are integers, you can use:

```java
ps.setInt(index, parameter.getCode());
```

and read via the matching getter.

When using `getInt`, distinguish SQL NULL from 0:

```java
int code = rs.getInt(columnName);

if (rs.wasNull()) {
    return null;
}

return decode(code);
```

Do not skip `wasNull()` and treat 0 as absent data.

Also confirm whether the code is truly numeric or a string identifier. Code `"010"` may need leading zeros preserved. Converting it to integer `10` loses a meaningful representation.

Choose Java, JDBC, and column types according to the code contract, not merely because current characters happen to be digits.

## 11. Handlers Do Not Validate Business State Transitions

The handler only knows:

```text
PAID <-> P20
```

It does not know whether a `CANCELLED` order may transition to `PAID`, whether the user has edit permission, or whether the row version is still valid.

Those rules belong in the service and conditional SQL.

Do not add queries or service calls inside a handler to validate state transitions. That triggers unexpected I/O during parameter binding or column reading and creates hard-to-control dependencies.

Nor does the handler commit, roll back, or close JDBC resources passed in by MyBatis.

## 12. Weighing Specific vs. Generic Handlers

When multiple enums have codes, it can be tempting to write one generic handler. That idea must address real differences:

- Which enum is being converted?
- Is the code type `String` or numeric?
- What are the code-getter and reverse-lookup methods?
- Are null and unknown-code policies identical?
- How does the registry supply concrete type information?

A handler without knowledge of the target enum cannot look at code `"A"` alone and know which enum's constant to construct.

You can use a common interface with a well-designed base class, or thin dedicated handlers per enum. Do not generalize prematurely before contracts are genuinely uniform.

Dedicated handlers like `OrderStatusCodeTypeHandler` benefit from explicit scope and metadata, easy testing, and no need to guess target types from an `Object`.

## 13. Verifying the Bidirectional Contract

Baseline verifications:

| Case | Expectation |
| --- | --- |
| Write each enum constant | Exact matching canonical code. |
| Read each canonical code | Exact matching enum constant. |
| Unsupported code | Chosen error or fallback policy. |
| SQL NULL | Does not turn into an unintended default code. |
| Duplicate code in declaration | Detected when the enum initializes. |
| Empty string, different case, whitespace | Handled strictly per contract. |
| `SELECT` by status | Filter parameter uses the same encoding rule. |
| Other mappings sharing the enum | Do not pick the wrong handler. |

Do not test only a round trip:

```text
PAID -> write -> read -> PAID
```

If both write and read use the same wrong code, a round trip can still pass.

Verify independently:

1. Write `PAID`, then read the column directly via JDBC to confirm `P20`.
2. Prepare a row with code `C90`, then read via Mapper to confirm `CANCELLED`.
3. Prepare an unfamiliar code to confirm the error policy.
4. Check SQL NULL binding in the conversion layer and `NOT NULL` constraints on the column within their proper scope.

Reads by column name, column index, and `CallableStatement` must follow the same rule. If the application uses stored procedures with `OUT` parameters, integration tests should cover that path.

When aiming to test `ResultSet` reading, make sure results are not merely served from cache.

## 14. Diagnosing Selection and Conversion Errors

| Symptom | Cause to Check |
| --- | --- |
| Writes `PAID` instead of `P20` | Parameter is not using the business-code handler. |
| Writes ordinal numbers | Selecting the ordinal-based enum handler. |
| Read fails on `P20` | Read path uses enum-name rule or handler is unregistered. |
| Insert works yet `SELECT` by status finds nothing | `WHERE` parameter is not encoded the same way. |
| SQL NULL becomes another status | Wrong null policy or primitive getter mistake. |
| Only one `resultMap` reads properly | Inconsistent handler configuration across mappings. |
| New code data breaks old versions | Deployment compatibility not designed. |
| Right handler exists yet goes unused | Check registry, JDBC type, and mapping configuration. |

A TypeHandler for business-code enums must express a stable storage contract: unique codes, clear writes, clear reads, and deliberate handling for out-of-contract data.

When the enum, schema, MyBatis metadata, and Mappers all follow that contract, the application can evolve code structure while preserving stored data meaning.
