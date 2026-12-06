# No Constructor or TypeHandler Found for Result Type

MyBatis must solve two distinct tasks when turning a data row into a Java object: converting JDBC values to the right Java types, and instantiating the object to hold those values. Errors about not finding a constructor belong to instantiation; errors about missing a TypeHandler belong to conversion. Both groups of errors can appear together when using immutable DTOs, Java records, enums, or custom value types.

For example, a `VARCHAR` column can be read as a `String`, yet MyBatis does not necessarily know how to turn it into an `OrderCode`. Even after obtaining an `OrderCode`, MyBatis still has to locate a constructor taking the right types—such as `Long`, `OrderCode`, and `BigDecimal`—to construct an immutable `OrderSummary`.

This lesson guides separating the two problems, inspecting the actual result mapping, and fixing the right spot while preserving your Java application's type design.

## 1. A result-processing model to keep in mind

You can picture a data row's path as follows:

```text
ResultSet from JDBC
       |
       | column names/labels and JDBC types
       v
Column -> Java type mapping
       |
       | TypeHandler reads and converts values
       v
Java values for each component
       |
       | constructor or instantiation followed by property setting
       v
Result object
```

This is an analytical model, not a literal call-order trace of every internal branch. In practice, MyBatis selects its object-creation strategy and prepares mappings before or during result reading.

Common mapping approaches:

| Result type | Typical handling |
| --- | --- |
| Single value like `String`, `Long`, `BigDecimal` | Matching TypeHandler reads value from result column |
| Ordinary JavaBean | Instantiate via matching constructor (typically no-arg), then map properties |
| Immutable DTO | Explicit constructor mapping or auto-constructor mapping when conditions are met |
| Single-column value type like `OrderCode` | Custom TypeHandler on property mapping or constructor arg |
| Multi-column, multi-part object | `resultMap`, constructor mapping, association, or equivalent mapping structure |

Adding a constructor does not automatically create JDBC conversions. Registering a TypeHandler does not automatically select the right constructor for every DTO.

## 2. Reading the error at the right layer

Depending on version and mapping path, messages may mention:

```text
No constructor found ...
```

```text
Error instantiating class ...
```

```text
No typehandler found for property ...
```

Do not rely on a single outer wrapper message. Extract the target class name, parameter type list if shown, column name, property name, and deepest cause.

| Sign | Hypothesis to check |
| --- | --- |
| No matching constructor found | Actual constructors do not match types, order, or count of mapped components |
| Error instantiating object with cause inside constructor | Constructor exists yet rejects data or throws an exception |
| Missing TypeHandler for property/constructor argument | Java type lacks a matching handler and has no nested mapping instead |
| `Cannot determine value type ...` or driver conversion error | SQL/JDBC type and how the handler reads the value are incompatible |
| Result type class not found | Wrong class name, alias, or runtime dependency; not a constructor-lookup error yet |
| Statement does not exist | Has not reached result mapping; check namespace and Mapper loading |
| Parameter mapping error before execution | May be missing a handler for input, not the result type |

A `TypeException` or `PersistenceException` does not by itself tell whether the fault is on input or output. Determine whether the failing step is setting parameters on `PreparedStatement`, reading `ResultSet`, or invoking a constructor.

## 3. Why immutable DTOs expose constructor errors easily

JavaBeans with a no-arg constructor are easy to map because MyBatis can instantiate the object first and assign relevant properties afterward. Immutable DTOs with `final` fields typically require values right at construction time.

Example:

```java
package com.example.order;

import java.math.BigDecimal;

public final class OrderSummary {
    private final Long id;
    private final OrderCode code;
    private final BigDecimal total;

    public OrderSummary(Long id, OrderCode code, BigDecimal total) {
        this.id = id;
        this.code = code;
        this.total = total;
    }

    public Long getId() {
        return id;
    }

    public OrderCode getCode() {
        return code;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

The constructor requires these exact three types:

```text
java.lang.Long
com.example.order.OrderCode
java.math.BigDecimal
```

If the mapping instead declares `Integer` for `id` or `String` for `code`, matching argument count alone is not enough to find the right constructor. `Long` and `long` are also distinct types when resolving constructor signatures via reflection; verify against actual declarations and MyBatis behavior rather than treating all numeric types as interchangeable.

A constructor accepting `OrderCode` does not mean JDBC can automatically convert `VARCHAR` into `OrderCode`. That is where a TypeHandler or an explicitly designed conversion step is needed.

### Do not rush to add an empty constructor

Adding a no-arg constructor may let a JavaBean be instantiated, yet gives no guarantee fields will be mapped properly. For an immutable DTO, that change also lets the object exist in an incomplete state.

Decide first whether the class should be mapped via properties or via constructor. Then configure the right strategy rather than adding a constructor merely to make the error disappear.

## 4. Custom value types require explicit conversion

Suppose an order code is a dedicated type:

```java
package com.example.order;

import java.util.Objects;

public final class OrderCode {
    private final String value;

    public OrderCode(String value) {
        Objects.requireNonNull(value, "Order code must not be null");
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "Order code must not be blank"
            );
        }
        this.value = value;
    }

    public String value() {
        return value;
    }
}
```

The database stores an `order_code VARCHAR` column. A clear rule is needed:

```text
Non-null VARCHAR -> String -> new OrderCode(value)
SQL NULL         -> null
OrderCode        -> string sent down to JDBC
```

`javaType="com.example.order.OrderCode"` only states what the target type is. It does not automatically declare how to convert that type's data.

If the database can store empty strings while the constructor forbids blank strings, the handler may be found and run properly yet `OrderCode`'s constructor still throws an exception. That is a data-rule violation, not a missing handler. Distinguish the two causes so you do not replace a data bug with silent coercion.

## 5. Writing a TypeHandler with all result-reading paths

Example handler reading an order code from `VARCHAR`:

```java
package com.example.order.type;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import com.example.order.OrderCode;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(OrderCode.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class OrderCodeTypeHandler
        extends BaseTypeHandler<OrderCode> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            OrderCode parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.value());
    }

    @Override
    public OrderCode getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return fromDatabase(resultSet.getString(columnName));
    }

    @Override
    public OrderCode getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return fromDatabase(resultSet.getString(columnIndex));
    }

    @Override
    public OrderCode getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return fromDatabase(statement.getString(columnIndex));
    }

    private OrderCode fromDatabase(String value) {
        return value == null ? null : new OrderCode(value);
    }
}
```

The three read methods cover reading by column name, column index, and `CallableStatement` output. If fixing only one branch of an existing handler, check which branch the application actually calls.

Here `getString` returns `null` for SQL `NULL`, so the returned string can be checked directly. With JDBC methods reading primitive types such as `getInt` or `getLong`, `wasNull()` must be used whenever SQL `NULL` needs to be distinguished from `0`.

`includeNullJdbcType=true` controls handler lookup when the JDBC type key in the registry is `null`, common in mappings that omit `jdbcType`. It does not mean SQL `NULL` data is automatically converted into a default domain value.

If you do not need a handler for every mapping of `OrderCode`, you can specify the handler on individual mappings instead of relying on global registration. This is helpful when one Java type is stored in multiple representations.

## 6. Registering the handler and checking its effective scope

`@MappedTypes` and `@MappedJdbcTypes` describe a handler, yet by themselves they do not scan the entire application to register every annotated class.

### 6.1. Spring Boot Starter

Example:

```yaml
mybatis:
  type-handlers-package: com.example.order.type
  mapper-locations: classpath*:/mappers/**/*.xml
```

Configuring the package lets the Starter's auto-configuration find and register matching handlers. Confirm the package is right, the class is present in the artifact, and the active factory is actually configured by these properties.

If the application builds `SqlSessionFactoryBean` manually, inspect the manual configuration path. Do not assume an auto-configuration property automatically applies to every manually created factory.

### 6.2. Plain MyBatis

Handlers can be registered in `mybatis-config.xml`:

```xml
<typeHandlers>
  <typeHandler
      handler="com.example.order.type.OrderCodeTypeHandler"/>
</typeHandlers>
```

This example relies on the annotation metadata on the handler. This block lives in the MyBatis config used to build the factory, not inside Mapper XML files holding SQL statements.

### 6.3. Specifying directly on the mapping

For a specific result component:

```xml
<result property="code"
        column="order_code"
        javaType="com.example.order.OrderCode"
        typeHandler="com.example.order.type.OrderCodeTypeHandler"/>
```

The snippet above fits a property-mapping strategy on the target class. For immutable DTOs not using property setters, specify the handler on `<arg>` inside constructor mapping as shown next.

Specifying `typeHandler` directly makes the mapping state which conversion to use. It is not equivalent to guaranteeing a global handler is registered for every Java-type/JDBC-type pair.

## 7. Fixing cleanly with explicit constructor mapping

For `OrderSummary(Long, OrderCode, BigDecimal)`, declare:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">
  <resultMap id="orderSummaryMap"
             type="com.example.order.OrderSummary"
             autoMapping="false">
    <constructor>
      <idArg column="order_id"
             javaType="java.lang.Long"/>
      <arg column="order_code"
           javaType="com.example.order.OrderCode"
           typeHandler="com.example.order.type.OrderCodeTypeHandler"/>
      <arg column="total_amount"
           javaType="java.math.BigDecimal"/>
    </constructor>
  </resultMap>

  <select id="findSummary" resultMap="orderSummaryMap">
    SELECT id AS order_id,
           order_code,
           total_amount
    FROM orders
    WHERE id = #{id}
  </select>
</mapper>
```

Interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderSummary findSummary(@Param("id") long id);
}
```

Key points:

1. `type` points to the exact DTO to construct.
2. Constructor argument order in the mapping matches the Java constructor.
3. `javaType` matches the constructor signature, including domain types.
4. `column` matches the column labels returned by the SQL query.
5. `OrderCode` is read through the specified handler.
6. The statement uses `resultMap`, not simultaneously declaring `resultType` for the same purpose.

`autoMapping="false"` keeps the example relying solely on explicitly specified components, avoiding extra columns accidentally triggering auto-mapping.

`<idArg>` marks an identifier component in constructor mapping. Do not assume every column declared with `<idArg>` will be converted by MyBatis into a domain identifier type without a handler.

### Mapping by constructor parameter names

MyBatis also supports declaring argument names in constructor mapping when parameter names can be resolved. When taking that approach, ensure name metadata is preserved via compilation settings or declared with the appropriate MyBatis parameter annotations.

Do not assume variable names in source always remain intact in bytecode. Mapping by order and type as above does not depend on constructor parameter-name discovery.

## 8. When should automatic constructor mapping be inspected?

Automatic constructor mapping works well for simple DTOs, yet results depend on class structure and mapping settings of the MyBatis version in use.

### 8.1. Multiple constructors

A DTO with multiple constructors requires clearer constructor selection:

```java
public Summary(Long id, String code) {
    // ...
}

public Summary(Long id, String code, BigDecimal total) {
    // ...
}
```

When using automatic constructor mapping, MyBatis's `@AutomapConstructor` can designate the constructor for this mechanism:

```java
@AutomapConstructor
public Summary(Long id, String code, BigDecimal total) {
    // ...
}
```

The annotation does not create a TypeHandler, does not fix column labels, and cannot turn a `String` into a `BigDecimal` if the underlying read path is incompatible. Picking the constructor solves only one part of the problem.

For complex mappings or stability across query changes, an explicit `<constructor>` usually yields clearer errors.

### 8.2. Column order and parameter order mismatch

In position-based automatic mode, changing SQL from:

```sql
SELECT id, order_code, total_amount
FROM orders
```

to:

```sql
SELECT order_code, id, total_amount
FROM orders
```

can feed values into different parameters than expected. Do not use `SELECT *` for a DTO whose automatic constructor mapping relies on column order.

When using name-based automatic mode, verify support requirements, configuration options, and your project's parameter-name metadata. Do not enable an option and skip verifying column labels.

### 8.3. `mapUnderscoreToCamelCase` does not perform type conversion

This setting helps name matching such as `total_amount` to `totalAmount` in applicable mapping mechanisms. It does not:

- Generate a missing constructor.
- Register a handler for `OrderCode`.
- Turn a JSON string into an arbitrary domain type.
- Collapse `Integer`, `Long`, and all numeric types into the same constructor signature.

If `column` is already explicitly declared in constructor mapping, check those declarations first before altering global name-mapping rules.

### 8.4. Java records and immutable classes

Java records use a canonical constructor rather than a JavaBean no-arg constructor. When using records, verify support in your project's MyBatis version and the active constructor-mapping path.

Do not convert a record into a mutable class merely to bypass an error. First compare the constructor, component types, column labels, and TypeHandlers; use explicit constructor mapping when you need tight control over the result contract.

## 9. Common reasons TypeHandlers are overlooked

### 9.1. Handler is in source but not in the factory

A multi-datasource application has multiple `Configuration` instances. A handler registered in factory A does not automatically appear in factory B.

When relying on the registry, you can check the required type pair:

```java
import com.example.order.OrderCode;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.TypeHandler;

TypeHandler<OrderCode> handler =
    factory.getConfiguration()
        .getTypeHandlerRegistry()
        .getTypeHandler(OrderCode.class, JdbcType.VARCHAR);

if (handler == null) {
    throw new IllegalStateException(
        "No registered handler for OrderCode/VARCHAR"
    );
}
```

This checks registration for a specific type pair. If a mapping specifies the handler directly, that mapping can work even without global registration for that pair. Read both `resultMap` and the registry when diagnosing.

### 9.2. Wrong type declaration

Declaring `javaType="java.lang.String"` while the constructor takes `OrderCode` makes two parts of the contract contradict each other. Likewise, a handler registered for an interface or supertype should not be assumed to cover every subclass in the way the application intends.

Check the exact Java class used by the mapping, not just a similar short name. Different dependency versions or classloaders can also complicate type matching; when in doubt, verify the running artifact and class-loading source.

### 9.3. Actual JDBC type differs from assumption

An SQL expression can change the type of a result column:

```sql
SELECT CAST(total_amount AS VARCHAR(100)) AS total_amount
FROM orders
```

Now the column name stays the same, yet the JDBC type and read path differ. Diagnose using the actual SQL query, JDBC metadata, and selected handler.

Do not add `jdbcType` arbitrarily just to silence errors. When declared, the value must accurately reflect how data is read and converted.

### 9.4. Multiple handlers for the same Java type

If one Java type has multiple storage representations, inspect carefully how MyBatis selects a handler when JDBC type is unspecified. Avoid guessing which handler becomes the default.

Specify the handler on the mapping whenever representations vary by column or query. Registering an overly broad handler for `Object` or `String` can affect many unrelated mappings.

### 9.5. Enum has invalid values

MyBatis includes built-in enum handlers, yet storage format must match read logic. If the database stores `P` while the enum declares `PENDING`, a handler reading by enum name will not automatically treat them as equivalent.

Such cases may require a handler mapping stable codes or adjusting the storage design. Invalid enum value errors differ from missing-handler errors. Using ordinals also carries risks when enum declaration order changes, so use them only intentionally with clear tests.

### 9.6. JSON, arrays, and database-specific types

A JSON column does not automatically turn into an arbitrary DTO merely because `resultType` points to that DTO. Similarly, UUIDs, ARRAYs, or vendor-specific types can depend on the driver and specific reading calls.

Handlers for these types must be tested against the project's real database engine and driver. Never conclude a configuration is right from a JDBC mock returning pre-built Java objects.

For a domain value assembled from multiple columns—such as an amount and a currency—design a `resultMap` or constructor mapping expressing those parts. Avoid hiding multi-column relationships inside a handler meant for single-column conversion.

## 10. SQL NULL and invalid data

After fixing constructors or handlers, edge cases can shift the error form:

| Data | Decision required |
| --- | --- |
| SQL `NULL` for wrapper component | Is `null` allowed in the DTO and constructor? |
| SQL `NULL` for primitive constructor parameter | `null` cannot be passed as a primitive; fix data contract or appropriate type |
| Empty string for `OrderCode` | Permitted by domain or requires fixing source data? |
| Numeric value exceeding Java type range | Use a type matching actual data |
| Missing portion from `LEFT JOIN` | Should a child object be created or should that relation be `null`? |
| Zero result rows | Distinguish from a row whose columns are `NULL` |

Do not silently turn SQL `NULL` into `0`, empty strings, or a default enum unless business rules specify it. That coercion may let the application proceed while corrupting data meaning.

Also check causes thrown from domain object constructors or factories. If a constructor rejects invalid data, adding a permissive constructor or catching and returning `null` inside a TypeHandler masks data-quality bugs.

## 11. Practical diagnostic workflow

### Step 1: Identify the active mapping

Retrieve the statement id, SQL query, effective `resultType` or `resultMap`, and executing factory. Ensure they belong to the artifact and profile of the failing run.

### Step 2: Identify the object-creation strategy

Is the target class a scalar, JavaBean, immutable DTO, or record? Is MyBatis using an explicit constructor, auto-selecting a constructor, or instantiating first and setting properties?

### Step 3: Compare the constructor signature

List the actual parameter count, order, and types. Compare against each `<arg>`, paying special attention to numeric types, primitives vs. wrappers, and domain types.

### Step 4: Inspect result columns

Check column labels, aliases, and JDBC types of the actual SQL query. A join or cast expression can produce a different result contract from the base table schema.

### Step 5: Check type conversion paths

For each component, determine which handler reads the data. For custom types, check factory registration or direct `typeHandler` attributes on the mapping.

### Step 6: Separate configuration errors from data errors

If the handler or constructor cannot be found, fix the mapping contract. If it is invoked yet the constructor or parser throws, inspect input values and conversion rules.

### Step 7: Re-test edge cases

Test normal rows, SQL `NULL`, invalid values, database-specific representations, and boundary values. Verify the returned object holds accurate values, not merely that the query stopped throwing.

## 12. Which tests prove the fix is right?

Test the two layers separately while still having a test execute a real query.

| Check | Goal |
| --- | --- |
| Handler reads valid value | Confirm JDBC-to-domain conversion works |
| Handler reads SQL `NULL` | Confirm null policy and `wasNull()` usage when needed |
| Handler encounters invalid domain data | Confirm errors are surfaced, not swallowed |
| Query using real `resultMap` | Confirm constructor, column labels, and handler work together |
| Query on target driver | Confirm real JDBC types and data representations |
| Test with specific factory | Catch missing registration in multi-datasource setups |

For the example above, prepare test rows with `id`, `order_code`, `total_amount`, call `findSummary`, and assert:

```java
OrderSummary summary = mapper.findSummary(existingOrderId);

assertNotNull(summary);
assertEquals(expectedId, summary.getId());
assertEquals("ORD-2026-001", summary.getCode().value());
assertEquals(
    0,
    expectedTotal.compareTo(summary.getTotal())
);
```

This shows illustrative assertions; fixtures, transactions, and database connections must be prepared in your project's tests. Compare `BigDecimal` by numerical value as shown when scale is not part of the asserted contract. If scale carries business meaning, assert scale explicitly as well.

A unit test proving a handler can call `new OrderCode(...)` does not prove MyBatis selected that handler. Conversely, checking the registry holds the handler does not prove constructor mapping is right. An integration query ties those two pieces of evidence together.

## 13. Three typical scenarios

### Scenario A: immutable DTO declared with overly simple `resultType`

**Observation:** DTO has multiple constructors, query returns multiple columns, error fails to pick a matching constructor.

**Investigation:** inspect which constructors automatic mapping considers, column order, and input types.

**Fix:** use explicit constructor mapping or intentional automatic configuration. Do not add an empty constructor and skip checking field values.

### Scenario B: right constructor exists yet handler is missing for domain type

**Observation:** mapping specifies `OrderCode` on an `<arg>`, yet no matching handler and no nested mapping alternative exist.

**Investigation:** registry of the right factory, handler scan package, Java type, and JDBC type in the mapping.

**Fix:** register `OrderCodeTypeHandler` or specify it directly on `<arg>`. Keep the constructor taking `OrderCode` if that is the intended domain design.

### Scenario C: handler is invoked yet data is invalid

**Observation:** deepest cause is `Order code must not be blank`, originating from `new OrderCode(value)`.

**Investigation:** inspect the data row and rules permitting empty strings; no need to keep hunting for a missing handler.

**Fix:** clean up source data or adjust domain rules if business requirements allow. Test both valid and invalid inputs to keep behavior intentional.

The fix is complete when MyBatis picks the right instantiation path, converts every column into the right Java type, and returns objects that preserve data semantics—including null and invalid values.