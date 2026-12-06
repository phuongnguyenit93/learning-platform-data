# Role of @MappedTypes and @MappedJdbcTypes

A TypeHandler with correct data conversion logic may still not be selected by MyBatis if its registration scope does not match. The two annotations `@MappedTypes` and `@MappedJdbcTypes` describe which types a handler is registered to handle.

They serve as metadata for MyBatis's registry. They do not scan the classpath automatically, alter the database schema, or replace the JDBC read/write code inside the handler.

In the **TypeHandler** chapter of the **MYBATIS** module, understanding these two annotations helps map parameters and results consistently while preventing a handler from applying too broadly or being skipped on the read path.

## 1. What Information Does the Registry Link?

Conceptually, `TypeHandlerRegistry` stores associations of the form:

```text
(Java type, JDBC type) -> TypeHandler
```

For example:

```text
(CustomerCode, VARCHAR) -> CustomerCodeTypeHandler
(CustomerCode, unspecified JDBC type) -> CustomerCodeTypeHandler
```

When building a parameter or result mapping, MyBatis uses the type information at that location to locate the matching handler.

Input metadata is not always complete. A `resultMap` may know a property is `CustomerCode` without declaring a JDBC type. This is a primary reason to understand registration when the JDBC type is left unspecified.

The registry belongs to a `Configuration`. If an application has multiple configurations or `SqlSessionFactory` instances, confirm the handler is registered in the configuration actually running the statement.

## 2. @MappedTypes Describes Java Types

Example:

```java
@MappedTypes(CustomerCode.class)
public class CustomerCodeTypeHandler
        extends BaseTypeHandler<CustomerCode> {
    // Conversion methods.
}
```

The annotation resides in package:

```java
org.apache.ibatis.type.MappedTypes
```

It tells MyBatis that when registering the handler class via the corresponding metadata-reading mechanism, this handler serves the Java type `CustomerCode`.

It does not specify:

- Table names.
- Column names.
- JavaBean property names.
- `@Param` parameter names.
- A specific `resultMap`.

For instance, `@MappedTypes(CustomerCode.class)` does not mean "only use for column `customer_code`." If multiple properties share the `CustomerCode` type, they all fall within the registration scope.

### Type inference from generics

A clear subclass declaration:

```java
BaseTypeHandler<CustomerCode>
```

already supplies type information MyBatis can use on suitable registration paths.

Thus, `@MappedTypes` is not mandatory for every handler. It is helpful when wanting explicit metadata or when class structure makes type inference harder.

Avoid raw types and assuming MyBatis always knows the target enum or value object.

### Multiple Java types

The annotation value can list multiple Java classes. However, the handler must genuinely be able to handle all of those types.

Do not list multiple enums or incompatible types just to "make sure it gets scanned." Metadata does not make an invalid cast safe.

## 3. @MappedJdbcTypes Describes JDBC Types

Example:

```java
@MappedJdbcTypes(JdbcType.VARCHAR)
```

or:

```java
@MappedJdbcTypes({
    JdbcType.VARCHAR,
    JdbcType.CHAR
})
```

The annotation resides in package:

```java
org.apache.ibatis.type.MappedJdbcTypes
```

It describes the JDBC types used when registering the handler for the corresponding Java type.

One Java type can have multiple storage representations. For example, an enum might have one column storing string codes and another storing integer codes. JDBC type can help distinguish the handlers.

However, this annotation is not a schema validator:

- It does not create or alter columns.
- It does not add `CAST` to SQL.
- It does not change `setString` into `setInt`.
- It does not check column length.
- It does not validate business data.

If the handler calls `ps.setString(...)`, that remains the JDBC operation executed by the handler's code. Registration metadata and conversion logic must match.

### Not a strict runtime blocklist

Registering a handler for `VARCHAR` should not be taken to mean "it can never be chosen when the JDBC type differs or is unspecified."

The registry also applies selection and fallback rules, and mappings can specify the handler class directly.

Therefore, treat the annotation as registration metadata rather than an enforcement gate restricting the handler strictly to the listed column types.

## 4. What Does includeNullJdbcType Mean?

Example:

```java
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
```

In addition to the `VARCHAR` association, MyBatis registers the handler for the case where **no JDBC type is specified** in the lookup key.

Conceptually:

```text
(CustomerCode, VARCHAR) -> handler
(CustomerCode, null)    -> handler
```

`null` here means "no JDBC type in the lookup metadata." It differs from a SQL NULL value.

| Concept | Meaning |
| --- | --- |
| `includeNullJdbcType=true` | Also register when the JDBC type key for handler selection is null. |
| Java `null` parameter | Input data with no value. |
| SQL NULL | Null value in the database. |
| `JdbcType.NULL` | A constant in the JDBC type enum, not a Java null key. |
| `jdbcTypeForNull` | Setting specifying the JDBC type used to bind null parameters when no matching declaration exists. |

Do not use these concepts interchangeably.

### Does not alter null-value handling

`includeNullJdbcType=true` does not:

- Allow a `NOT NULL` column to receive SQL NULL.
- Convert Java `null` to an empty string.
- Generate default values.
- Require the handler to return `null` on read.
- Replace null checks on JDBC getters.

The handler and mapping configuration must still handle null data according to their own contract.

### Default value

`includeNullJdbcType` defaults to `false`. That does not mean every `resultMap` omitting a JDBC type will certainly fail to use the handler; registry fallback rules still exist.

Declaring `true` makes explicit the intent that the handler is also an appropriate match for the Java type when JDBC type is unspecified.

## 5. Why Does the Read Path Often Expose Differences?

Consider the `resultMap`:

```xml
<result property="code"
        column="customer_code"
        javaType="com.example.customer.CustomerCode"/>
```

It knows the Java type but has no explicit `jdbcType`.

While constructing the mapping, MyBatis may need to look up a handler using:

```text
Java type = CustomerCode
JDBC type = unspecified
```

If the registry holds an entry for that key thanks to `includeNullJdbcType=true`, selection intent is clearer.

Another approach is declaring the matching JDBC type:

```xml
<result property="code"
        column="customer_code"
        javaType="com.example.customer.CustomerCode"
        jdbcType="VARCHAR"/>
```

Or specifying the handler explicitly on the result mapping.

Do not assume that because the physical table column is `VARCHAR`, every step of `resultMap` construction already holds identical `VARCHAR` metadata. Inspect what metadata the mapping path actually uses.

## 6. Fallback Rules When No Exact Pair Exists

Conceptually, when looking up a handler for a Java type and JDBC type, the registry may:

1. Search for an entry matching the requested JDBC type.
2. Search for an entry for unspecified JDBC type.
3. In cases where only one handler type exists in the registered set for that Java type, pick that option.

This is why a handler annotated only for `VARCHAR` may still get selected in some `resultMap`s that omit JDBC type.

Also remember the registry may already hold built-in defaults or previously registered handlers. Do not infer behavior from one isolated annotation without considering the final configuration state.

Conceptual examples:

| Registered Entries for T | Query Without JDBC Type | Point to Note |
| --- | --- | --- |
| Only one handler type for `VARCHAR` | May use the single-choice rule. | Do not rely on this as a contract across every config. |
| Handler exists at null JDBC type key | Prefers this matching entry per lookup rules. | May differ from the `VARCHAR` handler. |
| Multiple distinct handlers, missing null key | May lack a single unique selection. | Requires explicit metadata or explicit handler. |

Avoid memorizing a simplistic rule like "false always fails, true always works." Know which handlers are registered and whether statements carry local config.

## 7. Complete Example with a Value Object

Suppose `CustomerCode` is stored in a `VARCHAR` column.

### Java type

```java
package com.example.customer;

public final class CustomerCode {
    private final String value;

    public CustomerCode(String value) {
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException(
                "Customer code must not be empty"
            );
        }

        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

The example illustrates only the baseline contract; domain length limits or format checks must be added if business rules require them.

### Handler with metadata

```java
package com.example.persistence.type;

import com.example.customer.CustomerCode;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(CustomerCode.class)
@MappedJdbcTypes(
    value = JdbcType.VARCHAR,
    includeNullJdbcType = true
)
public final class CustomerCodeTypeHandler
        extends BaseTypeHandler<CustomerCode> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int index,
            CustomerCode parameter,
            JdbcType jdbcType) throws SQLException {

        ps.setString(index, parameter.getValue());
    }

    @Override
    public CustomerCode getNullableResult(
            ResultSet rs,
            String columnName) throws SQLException {

        return decode(rs.getString(columnName));
    }

    @Override
    public CustomerCode getNullableResult(
            ResultSet rs,
            int columnIndex) throws SQLException {

        return decode(rs.getString(columnIndex));
    }

    @Override
    public CustomerCode getNullableResult(
            CallableStatement cs,
            int columnIndex) throws SQLException {

        return decode(cs.getString(columnIndex));
    }

    private CustomerCode decode(String value)
            throws SQLException {

        if (value == null) {
            return null;
        }

        try {
            return new CustomerCode(value);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Cannot decode CustomerCode",
                ex
            );
        }
    }
}
```

The two annotations describe registration scope. The methods are what execute the conversion.

## 8. Annotations Do Not Automatically Discover Handlers

An annotated handler class that is never registered leaves the registry unaware of where to look for it.

You can register via package configuration:

```xml
<typeHandlers>
    <package name="com.example.persistence.type"/>
</typeHandlers>
```

Or register a single class:

```xml
<typeHandlers>
    <typeHandler
        handler="com.example.persistence.type.CustomerCodeTypeHandler"/>
</typeHandlers>
```

Or via Java:

```java
configuration.getTypeHandlerRegistry()
    .register(CustomerCodeTypeHandler.class);
```

Through these appropriate registration paths, MyBatis reads the handler's metadata to build the corresponding entries.

With Spring or Spring Boot, use the active integration configuration's registration or handler-scanning mechanism. Scanning Mapper interfaces and scanning TypeHandlers are separate steps.

A bean existing in the container or a `.class` file existing on the classpath does not by itself prove the handler is inside `TypeHandlerRegistry`.

## 9. Using the Handler Through the Registry

Mapper:

```java
public interface CustomerMapper {
    int insert(
        @Param("id") long id,
        @Param("code") CustomerCode code
    );

    CustomerRecord findById(@Param("id") long id);
}
```

`CustomerRecord` has properties `Long id` and `CustomerCode code`.

```xml
<mapper namespace="com.example.customer.CustomerMapper">

    <resultMap id="customerResult"
               type="com.example.customer.CustomerRecord">
        <id property="id" column="id"/>

        <result property="code"
                column="customer_code"
                javaType="com.example.customer.CustomerCode"/>
    </resultMap>

    <insert id="insert">
        INSERT INTO customers (id, customer_code)
        VALUES (
            #{id},
            #{code,javaType=com.example.customer.CustomerCode,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById"
            resultMap="customerResult">
        SELECT id, customer_code
        FROM customers
        WHERE id = #{id}
    </select>

</mapper>
```

On the parameter, JDBC type is declared as `VARCHAR`. In `resultMap`, JDBC type is omitted. With the registry configured as in the example, both paths resolve entries matching the same handler.

Declaring the Java type in the example clarifies lookup information; in many mappings, MyBatis can also infer it from the property type or relevant metadata.

The goal is not adding annotations for completeness' sake, but ensuring the registry and statements carry the right info to pick the same storage rule.

## 10. Explicit Configuration Has Its Own Role

A mapping can select the handler class directly:

```xml
<result property="code"
        column="customer_code"
        typeHandler="com.example.persistence.type.CustomerCodeTypeHandler"/>
```

Or on a parameter:

```xml
#{code,jdbcType=VARCHAR,typeHandler=com.example.persistence.type.CustomerCodeTypeHandler}
```

This is a point-of-mapping specification. Do not view annotations on the handler as an automatic filter blocking explicit assignments from using that class.

Similarly, a registration call supplying Java type and JDBC type directly creates the association for the provided values:

```java
configuration.getTypeHandlerRegistry().register(
    CustomerCode.class,
    JdbcType.VARCHAR,
    CustomerCodeTypeHandler.class
);
```

There is no simplistic rule that annotations always win or XML always wins in every scenario. Distinguish:

- How the registry was populated.
- The final entries present in the registry.
- Whether the mapping specifies a handler directly.

Avoid configuring the same contract in multiple places with conflicting values and then relying on load order to pick the winner.

## 11. Overly Broad Registration Scope

Suppose a handler converts customer code strings into a special representation and declares:

```java
@MappedTypes(String.class)
```

If registered broadly, it can affect many `String` parameters and columns that are not customer codes.

The same issue occurs when trying to register a custom handler for every `Enum` or a generic collection without concrete element-type information.

A value object like `CustomerCode` expresses a distinct contract via a distinct Java type. The registry can narrow scope without guessing from column names.

If the same Java type has multiple storage contracts, consider:

- Specifying handlers explicitly per mapping.
- Separating domain types if their meanings differ.
- Keeping registry configuration narrow and inspectable.

Do not use annotations as a "catch-all" and branch arbitrarily on incoming data values.

## 12. Multiple Handlers and Registration Conflicts

You can have:

```text
CustomerCode + VARCHAR -> HandlerA
CustomerCode + INTEGER -> HandlerB
```

When JDBC type is supplied clearly, the registry has additional info to select.

When JDBC type is absent, you need a default contract or an explicit mapping specification. Never expect MyBatis to inspect column values and guess which business policy applies.

If two handlers register the same key, configuration outcomes can vary with registration order. Package scan order must never be treated as a business priority mechanism.

Signs requiring review:

- Mixing package scanning with multiple manual class registrations.
- Multiple modules registering handlers for a common Java type.
- A handler adding `includeNullJdbcType=true` and shifting default selection.
- A mapping previously relying on the single-handler rule when a second handler is later added.

Adding a new handler can alter how an untouched legacy statement selects handlers.

## 13. Verifying the Registry After Configuration Completes

You can inspect selection per key:

```java
TypeHandlerRegistry registry =
    configuration.getTypeHandlerRegistry();

TypeHandler<CustomerCode> varcharHandler =
    registry.getTypeHandler(
        CustomerCode.class,
        JdbcType.VARCHAR
    );

TypeHandler<CustomerCode> unspecifiedJdbcHandler =
    registry.getTypeHandler(
        CustomerCode.class,
        (JdbcType) null
    );
```

Verify that results exist and match the expected classes in the application's actual configuration.

However, a correct registry does not prove statements are using that handler. A mapping could specify a different handler or supply an unexpected Java type.

Also verify:

| Case | What to Confirm |
| --- | --- |
| Write non-null value | Correct JDBC setter and storage representation. |
| Write null if contract permits | Appropriate JDBC type used to set SQL NULL. |
| `resultMap` without `jdbcType` | Selects the intended handler. |
| `resultMap` with `jdbcType` | Selects the matching entry. |
| Mapping with explicit `typeHandler` | Per-site rule applies accurately. |
| Second handler added for same Java type | Existing paths do not shift unexpectedly. |
| Multiple `Configuration`s | Every configuration requiring it has proper registration. |

For reads, use known database data. For writes, verify column representations independently of the handler itself so a symmetric bug across both directions does not look correct.

## 14. Diagnosing by Symptom

| Symptom | Where to Inspect |
| --- | --- |
| Annotated yet handler does not run | Whether the class is registered in the registry. |
| Writes right, reads wrong | Which Java type and JDBC type `resultMap` queries with. |
| Adding `includeNullJdbcType` does not fix NULL error | Confusing selection metadata with SQL NULL data. |
| Adding new handler changes old mapping behavior | Registration keys, default selection, and fallback rules. |
| Handler applies to unrelated columns | Java type scope too broad. |
| One `SqlSessionFactory` works, another fails | Registration config per `Configuration`. |
| Annotation says `VARCHAR` yet handler calls another setter | Conversion code disagrees with metadata. |
| Explicit mapping still uses a handler different from annotation expectations | Check `typeHandler` specified right at that site. |

`@MappedTypes` answers which Java types the handler registers for. `@MappedJdbcTypes` adds JDBC type scope and selection when JDBC type is unspecified. Class discovery, registry registration, and per-mapping handler selection still require explicit configuration and verification.

Keeping those three pieces clear ensures metadata reflects the real storage contract rather than becoming annotations added by trial and error until a query happens to run.
