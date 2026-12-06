# Declaring javaType, jdbcType, and TypeHandler for Parameters

## 1. Three Pieces of Information Participating in Parameter Assignment

When encountering `#{totalAmount}`, MyBatis must fetch the value from the input object and decide how to assign it to the JDBC statement. The property name only handles locating the data; how the data is passed down to the database also depends on types and converters.

In the **Parameters** chapter of the **MYBATIS** module, three concepts must be kept distinct:

- **javaType:** the Java type described by the parameter declaration, such as `java.lang.String` or `java.math.BigDecimal`.
- **jdbcType:** the corresponding JDBC type, such as `VARCHAR`, `NUMERIC`, or `TIMESTAMP`.
- **TypeHandler:** the component that assigns the Java value into JDBC and can read JDBC values back into Java.

MyBatis lets applications write SQL directly while mapping data consistently. These three pieces of metadata clarify the conversion contract at each parameter slot, especially when data may be `null`, inputs come from a `Map`, or domain types are not stored in their default representation.

Full example:

```xml
#{customerNote, javaType=java.lang.String, jdbcType=VARCHAR}
```

Example with a custom converter:

```xml
#{status, javaType=com.example.domain.OrderStatus, jdbcType=VARCHAR,
  typeHandler=com.example.persistence.type.OrderStatusTypeHandler}
```

You do not need to declare every attribute on every placeholder. You need to know when MyBatis already infers enough information and when explicit declarations prevent ambiguity or satisfy a storage contract.

## 2. Path from Placeholder to JDBC

```mermaid
flowchart TD
    A[Parameter expression in SQL] --> B[ParameterMapping]
    B --> C[Retrieve value from input object]
    B --> D[javaType, jdbcType, and handler info]
    C --> E[TypeHandler processes]
    D --> E
    E --> F{Is value null?}
    F -->|No| G[Assign via appropriate JDBC method]
    F -->|Yes| H[Assign SQL NULL with appropriate JDBC type]
    G --> I[PreparedStatement executes]
    H --> I
```

On the standard prepared-statement execution path, `#{...}` creates a `?` placeholder and a parameter-binding descriptor. The `TypeHandler` calls JDBC operations such as `setString`, `setLong`, `setBigDecimal`, or other suitable methods.

`jdbcType` is an input for type selection and handling; it does not generate a SQL statement with a `CAST`. Simply writing `jdbcType=NUMERIC` does not turn an invalid string into a valid business number.

Likewise, `javaType` in XML describes the expected type; it does not convert a wrongly typed input object into an instance of that class.

## 3. When Can You Let MyBatis Infer the Type?

Suppose a JavaBean has properties:

```java
private Long id;
private String customerNote;
private BigDecimal totalAmount;
```

When MyBatis knows the input type and can read the property types, many ordinary parameters can be written concisely:

```xml
WHERE id = #{id}
```

Or:

```xml
VALUES (#{id}, #{totalAmount})
```

MyBatis maintains a `TypeHandler` registry and type-inference mechanisms based on declarations or actual values. Therefore, you do not need to repeat `javaType=java.lang.Long` everywhere just because a column is `BIGINT`.

However, inference can become less clear in cases such as:

- Input is a `Map<String, Object>` with mixed value types.
- A property is declared too generically, such as `Object`.
- The value is `null`, leaving no runtime class to inspect.
- Multiple conversion choices exist for the same Java type.
- Domain types require custom storage, such as an enum stored as a single-character code.

Explicit declarations in the right places document intent. They do not replace input validation or schema constraints.

## 4. javaType Describes the Value's Java Type

### 4.1. Syntax

```xml
#{id, javaType=java.lang.Long}
#{totalAmount, javaType=java.math.BigDecimal}
```

You can use aliases supported or registered by MyBatis, though fully qualified names keep examples self-contained without relying on external alias configuration.

`javaType` is particularly useful with `Map`:

```java
Map<String, Object> values = new HashMap<>();
values.put("id", 101L);
values.put("totalAmount", new BigDecimal("120.50"));
values.put("customerNote", null);
```

Corresponding placeholder:

```xml
#{totalAmount, javaType=java.math.BigDecimal, jdbcType=NUMERIC}
```

### 4.2. Type Declaration Is Not Data Casting

If a `Map` contains:

```java
values.put("totalAmount", "one hundred twenty");
```

adding `javaType=java.math.BigDecimal` will not produce a valid `BigDecimal`. The selected handler may receive an object violating its contract and raise a conversion or cast error.

Convert inputs to the appropriate domain types before calling the Mapper. For money, construct a `BigDecimal` according to explicit rules—for example, from a valid decimal string—rather than relying on vague conversions inside SQL.

### 4.3. parameterType Has a Different Scope

`parameterType` on `<insert>` or `<select>` describes the overall parameter object when declared. `javaType` inside `#{...}` describes the value at one specific parameter slot.

Declaring `parameterType` does not supply missing `Map` keys and does not alter the naming structure created by `@Param`. Property naming and data types must each be verified separately.

## 5. jdbcType and NULL Values

### 5.1. JDBC Needs a Type to Assign Null

For a non-null value, the runtime object and `TypeHandler` usually give enough information to call the right setter method. With `null`, MyBatis cannot inspect a runtime class from the value.

Declaring:

```xml
#{customerNote, jdbcType=VARCHAR}
```

specifies the JDBC type used when assigning a `null` note. On the standard `BaseTypeHandler` path, `null` is handled before calling the method meant for non-null values.

This is especially important with drivers that reject a generic `null` type for the target slot.

### 5.2. jdbcTypeForNull Is the Global Fallback

MyBatis has the setting:

```xml
<settings>
  <setting name="jdbcTypeForNull" value="OTHER"/>
</settings>
```

`OTHER` is the usual default for this setting. When a `null` parameter has no per-mapping `jdbcType`, MyBatis can use this fallback value to bind `null` via the corresponding mechanism.

Some drivers or column types have different requirements. You can pick another fallback when it fits the whole environment, but do not change the global setting just because one special column failed without checking the remaining parameters.

Declaring `jdbcType` on the placeholder expresses the contract more accurately for columns with specific needs:

```xml
#{totalAmount, jdbcType=NUMERIC}
#{customerNote, jdbcType=VARCHAR}
```

### 5.3. Assigning NULL Does Not Alter SQL Condition Semantics

SQL:

```xml
WHERE customer_note = #{customerNote, jdbcType=VARCHAR}
```

with a `null` input does not automatically become:

```sql
WHERE customer_note IS NULL
```

`jdbcType` handles parameter binding; it does not change the comparison operator. If business logic needs rows with a `null` column, write dynamic SQL or a statement with `IS NULL` explicitly.

### 5.4. Do Not Use Primitives to Represent Optional Values

A `long` parameter cannot hold Java `null` under normal Java contracts. If a value may be absent, consider `Long` and check what `null` means in the application layer.

Allowing Java `null` does not mean the column accepts SQL `NULL`. A schema `NOT NULL` constraint can still reject the statement even after binding succeeds.

## 6. Some Common Type Pairs

| Java Value | Typical JDBC Type | Things to Watch |
| --- | --- | --- |
| `String` | `VARCHAR`, `CHAR`, or suitable string type | `CHAR` may have space-padding rules; Unicode depends on schema/driver |
| `Long` | `BIGINT` | Do not use for numbers exceeding `Long` range |
| `Integer` | `INTEGER` | Check range and nullability |
| `BigDecimal` | `NUMERIC`, `DECIMAL` | Precision, scale, and rounding rules must still be managed |
| `Boolean` | `BOOLEAN`, or engine-specific representation | `Y`/`N` code columns usually need a custom handler |
| `LocalDate` | `DATE` | Requires MyBatis/driver support for `java.time` |
| `LocalDateTime` | `TIMESTAMP` | Carries no time zone; do not substitute for all absolute instants |
| `byte[]` | `VARBINARY`, `BLOB` as needed | Size, streaming/reading, and driver affect behavior |
| Business enum | `VARCHAR`, `INTEGER`, or custom code | Decide explicitly between enum name, ordinal, or business code |

This table is a starting reference, not a universal casting chart for every database engine. Actual schema, JDBC driver, and `TypeHandler` together determine final behavior.

Specifically, declaring `jdbcType=DECIMAL` does not constrain a `BigDecimal` to two decimal places. If business rules require a fixed scale, normalize or reject non-conforming values before writing, and set appropriate precision/scale in the schema.

## 7. TypeHandler Is Where Conversion Happens

A `TypeHandler` bridges Java and JDBC in both directions:

- Setting parameters on a `PreparedStatement`.
- Reading data from a `ResultSet` or `CallableStatement` back into Java.

When types are known, MyBatis looks up a matching handler in `TypeHandlerRegistry`, or uses the explicitly specified handler. Selection details also cover fallback paths for unresolved types and runtime values.

Keep these points clear:

- `javaType` helps identify the Java type to handle.
- `jdbcType` can participate in handler lookup and `null` handling.
- `typeHandler` designates the exact handler for the declared slot.
- A handler for `String` usually binds via `String` JDBC methods; changing only the `jdbcType` label does not guarantee another business conversion will occur.

For `null` values, `BaseTypeHandler.setNonNullParameter` is not called on the standard `null` path. Therefore, do not place logic converting `null` into a default code solely inside that method expecting it to run for `null`.

If business logic needs a default value, decide clearly whether that belongs to input preparation, SQL, schema defaults, or a separately designed and tested handler mechanism.

## 8. Example: Enum Stored as a Business Code

### 8.1. Storage Contract

Suppose Java order statuses are:

| Java Enum | Code in `status` Column |
| --- | --- |
| `DRAFT` | `D` |
| `CONFIRMED` | `C` |
| `CANCELLED` | `X` |

These are business codes, not `enum.name()` and not enum ordinals.

Illustrative schema:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(1) NOT NULL,
    customer_note VARCHAR(200),
    CONSTRAINT purchase_order_status_valid CHECK (status IN ('D', 'C', 'X'))
);
```

Specifying `javaType=OrderStatus` does not automatically teach MyBatis that `CONFIRMED` must be saved as `C`. A `TypeHandler` is needed to implement that contract.

### 8.2. Enum

```java
package com.example.domain;

public enum OrderStatus {
    DRAFT("D"),
    CONFIRMED("C"),
    CANCELLED("X");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }
}
```

### 8.3. Custom TypeHandler

```java
package com.example.persistence.type;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import com.example.domain.OrderStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class OrderStatusTypeHandler extends BaseTypeHandler<OrderStatus> {
    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            OrderStatus parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getCode());
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet, String columnName)
            throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public OrderStatus getNullableResult(ResultSet resultSet, int columnIndex)
            throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public OrderStatus getNullableResult(
            CallableStatement statement, int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private OrderStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        for (OrderStatus status : OrderStatus.values()) {
            if (status.getCode().equals(code)) {
                return status;
            }
        }
        throw new SQLException("Unsupported order status code");
    }
}
```

Reading via `getString` distinguishes SQL `NULL` by returning `null`. With JDBC getters returning primitives, a handler must follow `wasNull()` rules so `NULL` is not confused with `0` or `false`.

Do not store parameters or `ResultSet`s in handler instance fields. A registered handler can be reused across many sessions, so per-call state must live in method arguments and local variables.

Throwing an exception for unknown codes keeps the data contract explicit. Do not silently fall back from an unknown code to `DRAFT` unless the business rules explicitly define that rule.

## 9. Specifying the Handler Directly on the Parameter

### 9.1. Input JavaBean

```java
package com.example.domain;

import java.math.BigDecimal;

public class PurchaseOrder {
    private Long id;
    private BigDecimal totalAmount;
    private OrderStatus status;
    private String customerNote;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
    public String getCustomerNote() { return customerNote; }
    public void setCustomerNote(String customerNote) {
        this.customerNote = customerNote;
    }
}
```

Mapper:

```java
package com.example.persistence;

import com.example.domain.PurchaseOrder;
import org.apache.ibatis.annotations.Param;

public interface PurchaseOrderMapper {
    int insert(PurchaseOrder order);
    PurchaseOrder findById(@Param("id") long id);
}
```

A single JavaBean without `@Param` is passed directly in the insert example. Thus the placeholder is `#{status}`, not `#{order.status}`. If you add `@Param("order")`, adjust the parameter paths accordingly.

### 9.2. Mapper XML Covering Both Write and Read Directions

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.PurchaseOrderMapper">
  <resultMap id="orderResult" type="com.example.domain.PurchaseOrder">
    <id property="id" column="id"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="customerNote" column="customer_note"/>
    <result property="status" column="status"
            javaType="com.example.domain.OrderStatus"
            jdbcType="VARCHAR"
            typeHandler="com.example.persistence.type.OrderStatusTypeHandler"/>
  </resultMap>

  <insert id="insert" parameterType="com.example.domain.PurchaseOrder">
    INSERT INTO purchase_order (id, total_amount, status, customer_note)
    VALUES (
      #{id, javaType=java.lang.Long, jdbcType=BIGINT},
      #{totalAmount, javaType=java.math.BigDecimal, jdbcType=DECIMAL},
      #{status, javaType=com.example.domain.OrderStatus, jdbcType=VARCHAR,
        typeHandler=com.example.persistence.type.OrderStatusTypeHandler},
      #{customerNote, javaType=java.lang.String, jdbcType=VARCHAR}
    )
  </insert>

  <select id="findById" resultMap="orderResult">
    SELECT id, total_amount, status, customer_note
    FROM purchase_order
    WHERE id = #{id, jdbcType=BIGINT}
  </select>
</mapper>
```

The example intentionally writes full type metadata on placeholders to make each role clear. With standard JavaBean types that are inferred accurately, you can drop redundant `javaType` attributes once the contract is clear, while keeping declarations needed for `null` and custom conversions.

Specifying a handler on a placeholder controls parameter binding at that slot. It does not automatically apply to result columns of every query. Hence, the example also configures the read direction in `resultMap` so code `C` maps back to `OrderStatus.CONFIRMED`.

At the same time, a handler supporting `null` does not mean the schema permits `status` to be `null`. The `status` column here is `NOT NULL`; input must still be validated per business contract.

## 10. Registering a TypeHandler for Reuse

If you want to apply the same rule across many statements, register the handler when building configuration:

```xml
<typeHandlers>
  <typeHandler handler="com.example.persistence.type.OrderStatusTypeHandler"/>
</typeHandlers>
```

The `@MappedTypes` and `@MappedJdbcTypes` annotations on the handler supply registration metadata here. The `<typeHandlers>` section must follow the element order in `mybatis-config.xml`, appearing before sections like `environments` and `mappers`.

`includeNullJdbcType=true` allows registering the handler for Java-type lookups even when the JDBC type is unspecified. It does not mean turning every SQL `NULL` into a default enum.

Having annotations on a class on the classpath does not automatically register it. You need a loading mechanism—such as declaring `<typeHandler>`, package scanning via a supported mechanism, or registering in Java:

```java
configuration.getTypeHandlerRegistry()
    .register(OrderStatusTypeHandler.class);
```

Perform registration during bootstrap before using the factory, never mutating the registry while requests are concurrently running.

When registering globally, evaluate its impact on every place using the same Java type. If the same enum is stored using two different encodings in two columns, declare handlers per slot or design distinct domain types instead of letting a global registration break half your statements.

## 11. Observing Both Write and Read Directions

Assume `factory` has loaded the Mapper, the handler is on the classpath, and the schema is prepared in the test database:

```java
PurchaseOrder input = new PurchaseOrder();
input.setId(101L);
input.setTotalAmount(new BigDecimal("120.50"));
input.setStatus(OrderStatus.CONFIRMED);
input.setCustomerNote(null);

try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
    try {
        int changed = session.getMapper(PurchaseOrderMapper.class).insert(input);
        if (changed != 1) {
            throw new IllegalStateException("Failed to insert exactly one order");
        }
        session.commit();
    } catch (RuntimeException failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}

try (SqlSession session = factory.openSession()) {
    PurchaseOrder stored = session.getMapper(PurchaseOrderMapper.class)
        .findById(101L);

    if (stored == null
            || stored.getStatus() != OrderStatus.CONFIRMED
            || stored.getCustomerNote() != null
            || stored.getTotalAmount().compareTo(new BigDecimal("120.50")) != 0) {
        throw new IllegalStateException("Data conversion contract mismatch");
    }
}
```

`BigDecimal` belongs to `java.math`, and session/executor types belong to `org.apache.ibatis.session`. The domain and Mapper classes are those declared in the example.

Reading in a new session separates the check from the write session's local cache. Check the raw value in the `status` column as well if you want to prove the stored representation is `C` rather than merely seeing the Java enum round-trip cleanly:

```sql
SELECT status, customer_note, total_amount
FROM purchase_order
WHERE id = 101;
```

Expect `status` to be `C`, `customer_note` to be SQL `NULL`, and `total_amount` to be `120.50` in the schema's numeric type. A simple round-trip test alone can miss the case where both write and read paths share a symmetrically wrong rule.

## 12. Common Errors and How to Identify Them

| Symptom | Causes to Consider | What to Check |
| --- | --- | --- |
| Fails only when parameter is `null` | Driver rejects fallback `jdbcType`, or column forbids `NULL` | Placeholder `jdbcType`, `jdbcTypeForNull`, and schema constraints |
| Cast error inside handler | Input value does not match expected `javaType`/handler | Runtime type of the value, especially with `Map` |
| Stores name `CONFIRMED` instead of code `C` | Custom handler was not selected | Handler registration or placeholder declaration |
| Writes cleanly, fails reading enum | Read side uses a different handler, or column has unexpected code | `resultMap`, registry, and raw column value |
| Column is `NULL`, object gets `0`/`false` | Primitive-reading handler mishandles `wasNull` | `getNullableResult` code and wrapper types |
| Handler not found | Incompatible Java/JDBC types or missing registration | Class name, classpath, registry, and type pair |
| Parameter not found | Wrong input name or path | `@Param`, DTO, `Map`, and placeholder; not a JDBC conversion error yet |
| Value rounded or rejected | Precision/scale and database rules | Validate `BigDecimal` before writing and inspect actual schema |

If an error happens only with one driver, do not jump to assuming the Mapper SQL is wrong or the handler must change globally. Check the exact `null` type and JDBC operations supported by that driver.

If `jdbcType` is already right yet the value is still rejected, check string length, numeric range, constraints, and data state. Proper binding does not make out-of-contract data valid.

## 13. Misleading Fixes

### 13.1. Switching to String Substitution Does Not Fix Parameter Types

Do not replace:

```xml
#{totalAmount, jdbcType=DECIMAL}
```

with:

```xml
${totalAmount}
```

to dodge a `TypeHandler` error. `${...}` becomes SQL text rather than going through prepared-statement value assignment; it does not fix wrongly typed data and alters the input-handling contract.

### 13.2. Do Not Wrap Value Placeholders in Quotes

Write:

```xml
VALUES (#{customerNote, jdbcType=VARCHAR})
```

rather than placing `#{...}` inside SQL quotes. A JDBC placeholder must remain a parameter slot; strings with quotes are handled by the driver during binding without the application wrapping them in quotes.

### 13.3. jdbcType Is Not Any Arbitrary DDL Type Name

Use names from `org.apache.ibatis.type.JdbcType`, such as `VARCHAR` or `DECIMAL`. Do not substitute column names or vendor-specific DDL type strings expecting MyBatis to understand them across all engines.

### 13.4. numericScale Does Not Replace Business Validation for Every IN Parameter

Certain parameter mapping attributes serve specific contexts such as stored procedure parameters and numeric values. Do not treat adding `numericScale=2` as a universal mechanism to coerce every input `BigDecimal` into a two-decimal currency amount.

Normalize scale or raise errors where rounding rules are explicit, then verify how JDBC and the schema process that value.

## 14. Scope of Responsibility for a Good TypeHandler

A handler should focus strictly on representing data between Java and JDBC. Do not put the following inside a handler just because it sits on the data-access path:

- Opening transactions or committing part of a business operation.
- Calling another Mapper to look up data for each value.
- Storing the current tenant or most recent parameter value in shared mutable fields.
- Silently rewriting invalid data into another business state unknown to the caller.

Such practices break conversion boundaries, cause hidden queries, or leak state across sessions.

A handler may hold immutable configuration where appropriate, but per-call data must stay in method parameters and local variables. Any helper objects such as formatters must also be thread-safe when the handler is reused.

In Spring Boot, handlers can be registered via integration configuration or package scanning. Whichever method you use, verify the active factory loaded the right handler; having a class in source code does not prove it is active for the running statement.

## 15. Testing Data-Type Contracts

Valuable test cases for the order example include:

1. Write `DRAFT`, `CONFIRMED`, and `CANCELLED` and verify codes `D`, `C`, and `X` directly in the database.
2. Read each valid code back and confirm the expected enum.
3. Write both `null` and non-null `customerNote`, verifying SQL `NULL` vs. empty string behavior on the target database.
4. Test unsupported codes per the handler contract via a dedicated unit test or fixture; if the schema already blocks bad codes, do not drop real constraints just to insert corrupt data.
5. Test decimal numbers at precision/scale business boundaries.
6. With `Map` inputs, test both rightly typed and wrongly typed values so errors fail at a clear boundary.
7. For date/time or specialized types, run against the target driver and database engine.

Mocking only to confirm `setString` was called is insufficient for integration needs. Also inspect the actual stored rows and returned Java objects when the contract depends on the driver, `null`s, or schema.

Logs can help show parameters, but do not dump sensitive data just to verify a handler. Use synthetic fixtures with known values and required type info.

## 16. Reinforcement Exercises

### Exercise 1: Distinguishing the Three Attributes

In the `status` placeholder, which attribute describes the Java enum type, which describes the string JDBC type, and which component converts `CONFIRMED` to `C`?

**Hint:** `javaType` describes `OrderStatus`, `jdbcType` describes `VARCHAR`, and `OrderStatusTypeHandler` performs the conversion to code `C`.

### Exercise 2: NULL in WHERE

With `jdbcType=VARCHAR`, searching via `customer_note = #{customerNote}` with `null` returns no rows that have a `null` column. Why?

**Hint:** Binding `null` with the right type does not alter SQL comparison semantics. Business logic needs `IS NULL` or appropriate dynamic SQL.

### Exercise 3: Wrongly Typed Map

A `Map` holds `totalAmount` as a spell-out string in words; XML adds `javaType` `BigDecimal`. Is that enough to convert it into a valid number?

**Hint:** No. Input data must be converted/validated per business rules before calling the Mapper.

### Exercise 4: Configuring Only the Write Direction

An insert uses the status-code handler, while select uses default enum reading. What should you check if code `C` fails to read back as `CONFIRMED`?

**Hint:** Check the read-direction handler in `resultMap` or global registry. Specifying it on a placeholder does not cover select results automatically.

### Exercise 5: Null in BaseTypeHandler

Does putting `null`-handling logic inside `setNonNullParameter` ensure it runs when the parameter value is `null`?

**Hint:** No. `BaseTypeHandler`'s `null` path is handled separately. Define the `null` contract and where that rule runs explicitly.

### Exercise 6: Shared Handler

A handler saves the `ResultSet` it just read into a field for another method to use later. Why is this inappropriate?

**Hint:** The resource belongs to a specific execution, may already be closed, and can be overwritten by another thread when the handler is reused.

## 17. Key Takeaways

`javaType` describes the Java value, `jdbcType` describes the associated JDBC type, and `TypeHandler` performs the conversion. When MyBatis already infers accurately, placeholders can stay concise; when `null`, `Map`, or custom domain types create ambiguity, scoped explicit declarations keep the contract stable.

Verify both raw database contents and Java objects after reading. For custom handlers, keep two-way rules consistent, handle `null` per contract, and never store per-request state in shared components.