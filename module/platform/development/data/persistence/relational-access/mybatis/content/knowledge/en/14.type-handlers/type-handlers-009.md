# Registration by Java Type, JDBC Type, and Scope of Use

In MYBATIS, the application proactively writes SQL and declares how parameters and results map to Java. A TypeHandler may be implemented properly yet still go unused where intended if its registration info does not match the mapping's Java/JDBC types, or if it has not been registered in the configuration the Mapper uses.

Conversely, an overly broad handler registration can alter how unrelated properties are read and written. Therefore, you must decide not only "how to convert" but also "for which Java type, which JDBC type, and which usage sites."

This lesson belongs to the **TypeHandler** chapter and focuses on registration options, the conceptual lookup mechanism, and impact boundaries. The content connects placeholders, `resultMap`, `SqlSessionFactory`, and testing, applying equally to direct MyBatis and Spring Boot integrations.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish writing a TypeHandler class from registering it in configuration.
- Use `@MappedTypes`, `@MappedJdbcTypes`, or appropriate XML registration.
- Explain the meaning of `includeNullJdbcType`.
- Choose between type-based registration and specifying at a placeholder/result mapping.
- Recognize conflicts when multiple handlers handle the same type pair.
- Verify the write direction, read direction, and mappings that must remain unaffected.

## 2. Three Independent Decisions

When adding a new conversion, separate three questions:

| Decision | Example |
| --- | --- |
| Conversion rule | `EmailAddress` is stored as a verbatim string |
| Lookup metadata | Java type `EmailAddress`, JDBC `VARCHAR` |
| Scope of application | Every `EmailAddress` property in one `Configuration`, or only one specific mapping |

Writing an `EmailAddressTypeHandler` class does not automatically make the other two decisions. Annotations on the class only provide metadata; the class must still be registered in MyBatis configuration or specified at the usage site.

Do not expect every class on the classpath to be automatically discovered and applied to every Mapper.

## 3. MyBatis Looks Up Handlers Based on Type Information

A helpful mental model:

```text
Does the mapping specify typeHandler directly?
    → use that choice in the mapping contract

Otherwise:
    Java type + JdbcType info at the mapping site
        → look up in TypeHandlerRegistry
        → corresponding fallback rules
```

This is a conceptual description, not a replacement for the full resolution algorithm for every parameter/result kind.

Key points:

- Java type can come from a JavaBean property, a `javaType` declaration, or appropriate runtime info.
- `JdbcType` may be explicitly specified or left unspecified when building the mapping.
- The registry has fallback rules, including registrations without a concrete `JdbcType` and picking a unique handler where appropriate.
- Do not design competing handlers and rely on fallbacks for MyBatis to guess each column's business meaning.

The registry does not look at column names `billing_email`, `shipping_email` and choose two different rules just because the column names suggest different roles. Column names, data types, and handler scope must be wired through explicit configuration.

## 4. Example of a Specialized Java Type

Suppose the application has a value object `EmailAddress` instead of using `String` for everything:

```java
package com.example.contact;

public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress of(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
        return new EmailAddress(value);
    }

    public String getValue() {
        return value;
    }
}
```

The example checks only null/blank to keep the focus on handler registration. Email format validation, length checks, and normalization rules must be decided per the real application. Do not automatically change case or trim whitespace during storage unless the contract requires it.

A dedicated Java type expresses scope: a handler for `EmailAddress` does not automatically become the handler for every `String` in the system.

## 5. TypeHandler with Clear Java/JDBC Metadata

```java
package com.example.contact;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(EmailAddress.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class EmailAddressTypeHandler
        extends BaseTypeHandler<EmailAddress> {

    @Override
    public void setNonNullParameter(
        PreparedStatement statement,
        int index,
        EmailAddress parameter,
        JdbcType jdbcType
    ) throws SQLException {
        statement.setString(index, parameter.getValue());
    }

    @Override
    public EmailAddress getNullableResult(
        ResultSet resultSet,
        String columnName
    ) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public EmailAddress getNullableResult(
        ResultSet resultSet,
        int columnIndex
    ) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public EmailAddress getNullableResult(
        CallableStatement statement,
        int columnIndex
    ) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private EmailAddress decode(String value) throws SQLException {
        if (value == null) {
            return null;
        }
        try {
            return EmailAddress.of(value);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                "Email data does not conform to application contract",
                exception
            );
        }
    }
}
```

The handler uses the same rule across all three read paths: by column name, by index, and from `CallableStatement`. SQL NULL stays `null`, never turned into an object holding a dummy string.

The class holds no state for a particular request. Do not add fields like the email being processed, current tenant, or most recent read result; the handler may be configured for reuse across many operations.

### 5.1. MappedTypes describes the Java type

```java
@MappedTypes(EmailAddress.class)
```

declares the Java type the handler serves when registered through the annotation-reading mechanism.

MyBatis can also infer the type from suitable generic structures like `BaseTypeHandler<EmailAddress>`, yet explicit metadata keeps readers and registration config from falling back to a generic type like `Object`.

### 5.2. MappedJdbcTypes describes the JDBC registration scope

```java
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
```

states that the handler registers for `VARCHAR` and additionally registers for lookups where `JdbcType` is not specified via the annotation mechanism.

Annotations do not check DDL, turn `VARCHAR` into another type, or guarantee every driver retains data identically. The handler must still align with the actual column and JDBC calls.

## 6. includeNullJdbcType Does Not Mean "Allow Null Data"

This is the most common source of confusion.

There are two meanings of the word null:

| Case | What Is Null Referring To? |
| --- | --- |
| `includeNullJdbcType = true` | `JdbcType` metadata is unspecified in the registry lookup key |
| Value `contactEmail = null` | The parameter or column data is actually null |

In a result mapping, MyBatis may know the Java property is `EmailAddress` while `JdbcType` is undeclared. Registering for the conceptual pair `(EmailAddress, unspecified JdbcType)` makes handler selection clearer by intent.

When only one suitable handler exists for the Java type, MyBatis's fallback rules can still pick it. Therefore, do not assert as an absolute rule that omitting `includeNullJdbcType=true` always makes every read fail.

However, when a Java type has multiple JDBC representations or multiple handlers, do not rely on a coincidence of "only one handler registered." Specify the registration or mapping explicitly and verify against the real configuration.

To handle null data on write, you still need a nullable contract, appropriate `jdbcType` information when the driver requires it, and `BaseTypeHandler`/`jdbcTypeForNull` null-parameter handling. `includeNullJdbcType` does not replace any of those.

## 7. Ways to Put a Handler into Configuration

### 7.1. Register class and use annotation metadata

In the `<typeHandlers>` section of MyBatis configuration:

```xml
<typeHandlers>
    <typeHandler handler="com.example.contact.EmailAddressTypeHandler" />
</typeHandlers>
```

This lets the registration mechanism read the metadata declared on the example class. The configuration must be loaded into the exact `Configuration`/`SqlSessionFactory` running the Mapper.

### 7.2. Declare Java/JDBC pair in XML

A concrete registration alternative:

```xml
<typeHandlers>
    <typeHandler
        javaType="com.example.contact.EmailAddress"
        jdbcType="VARCHAR"
        handler="com.example.contact.EmailAddressTypeHandler" />
</typeHandlers>
```

This is an alternative configuration option, not a requirement to repeat both examples.

When declaring a type pair directly, understand its registration scope. Do not assume an XML entry with `jdbcType="VARCHAR"` automatically adds every key without a `JdbcType` simply because the handler class also carries an annotation.

If a read mapping needs an entry without a specific `JdbcType`, pick the matching registration mechanism or declare `jdbcType`/`typeHandler` directly on the mapping. Tests must confirm the exact configuration branch you actually use.

### 7.3. Package scanning

Another option:

```xml
<typeHandlers>
    <package name="com.example.contact.typehandler" />
</typeHandlers>
```

The package must contain the handlers you truly want registered; if moving the example class there, update package/qualified names accordingly.

Package scanning keeps config concise, yet also means any new handler class added to the package affects the registry. Keep the package intentional; avoid scanning an overly broad area for convenience.

In a Spring Boot app using MyBatis integration, the integration's config/scanning mechanism must wire into the right `SqlSessionFactory`. Having an annotation on a class or a Spring bean does not automatically register it across every factory in the app.

### 7.4. Registering via Java

You can register via the `Configuration` used to build the `SqlSessionFactory`:

```java
configuration.getTypeHandlerRegistry().register(
    EmailAddressTypeHandler.class
);
```

This example assumes `Configuration` is being prepared and the handler class is imported. Registration must occur during initialization before dependent mappings are constructed/used by design.

Never mutate the registry per request to pick a tenant or output format. That is shared configuration state, not a parameter of a Mapper call.

## 8. Example Using Type-Based Registration for Both Writes and Reads

### 8.1. Schema and JavaBean

```sql
CREATE TABLE customer_contact (
    id BIGINT PRIMARY KEY,
    contact_email VARCHAR(255)
);
```

```java
package com.example.contact;

public class ContactRow {
    private Long id;
    private EmailAddress contactEmail;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public EmailAddress getContactEmail() { return contactEmail; }
    public void setContactEmail(EmailAddress contactEmail) {
        this.contactEmail = contactEmail;
    }
}
```

`EmailAddress` does not need to be mapped as an association with child columns. TypeHandler is responsible for turning one column value into that value object.

### 8.2. Mapper interface

```java
package com.example.contact;

import org.apache.ibatis.annotations.Param;

public interface ContactMapper {
    int insert(ContactRow row);

    ContactRow findById(@Param("id") Long id);
}
```

### 8.3. Mapper XML

This example assumes the handler is registered using the annotation metadata shown earlier, including `includeNullJdbcType=true`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.contact.ContactMapper">

    <resultMap id="contactRowMap"
               type="com.example.contact.ContactRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="contactEmail"
                column="contact_email"
                javaType="com.example.contact.EmailAddress" />
    </resultMap>

    <insert id="insert">
        INSERT INTO customer_contact (id, contact_email)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{contactEmail,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="contactRowMap">
        SELECT id, contact_email
        FROM customer_contact
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

The write direction knows `contactEmail` has a concrete Java type from the JavaBean and `JdbcType` `VARCHAR`. The read direction in `resultMap` declares `EmailAddress` without specifying `JdbcType`, illustrating why registration keys without `JdbcType` matter.

Do not copy omitting `JdbcType` in the example to every config and rely on guesswork. Registration, target type, and actual handler must align in the running environment.

## 9. Specifying a Handler Directly at One Mapping

If a rule belongs to just one column or statement, you can choose the handler locally.

Placeholder:

```xml
#{contactEmail,
  javaType=com.example.contact.EmailAddress,
  jdbcType=VARCHAR,
  typeHandler=com.example.contact.EmailAddressTypeHandler}
```

Result mapping:

```xml
<result property="contactEmail"
        column="contact_email"
        javaType="com.example.contact.EmailAddress"
        jdbcType="VARCHAR"
        typeHandler="com.example.contact.EmailAddressTypeHandler" />
```

These declarations are point-of-use alternatives for the corresponding parts of the example. You do not need to both register multiple ways and repeat declarations everywhere without clear reason.

Local selection makes intent visible right inside the Mapper. It helps when:

- The same Java type has multiple storage forms across different columns.
- One column requires custom conversion while the rest use standard handlers.
- You want to limit blast radius during incremental data migration.

Both directions must be checked. Placing a handler only on the write placeholder does not guarantee a read statement with a different `resultType` shares the same conversion contract.

## 10. Registration Scope Lives in Configuration

In MyBatis, the registry belongs to the configuration used by a `SqlSessionFactory`. Sessions created from the same factory share those configured mappings/handlers.

```text
Configuration A
    → TypeHandlerRegistry A
    → SqlSessionFactory A
    → SqlSessions of A

Configuration B
    → TypeHandlerRegistry B
    → SqlSessionFactory B
    → SqlSessions of B
```

Registering on A does not mean B has the same configuration. This matters in multi-datasource/multi-factory apps or separately initialized test contexts.

The word "global" when discussing type registration usually means within the relevant `Configuration`, not a single static variable across the entire JVM or all services.

A transaction is not a handler registration boundary. Starting a new transaction does not re-select converters based on business context while configuration stays the same.

## 11. Multiple Handlers for One Type: Decide Where Each Is Used

Suppose an application has two ways to store `Money`:

```text
Money ↔ DECIMAL: value in major currency units.
Money ↔ BIGINT: count of minor units per a defined rule.
```

Two distinct `JdbcType`s can distinguish registrations, provided each has a clear contract and supplies the right metadata at the point of use.

If `resultMap` only knows `Money` without a `JdbcType` or local choice, multiple storage formats make intent ambiguous. Do not expect MyBatis to inspect column names and guess "this column is cents, that column is decimal."

An even harder case:

```text
String ↔ VARCHAR for email.
String ↔ VARCHAR for JSON.
String ↔ VARCHAR for plain text.
```

That is the same type pair with multiple meanings. Type-based registries do not distinguish individual fields by business name.

Design directions:

| Need | Suitable Direction to Consider |
| --- | --- |
| One rule for a dedicated Java type | Register by Java/JDBC type |
| One column with an exceptional rule | `typeHandler` directly on placeholder/result mapping |
| Same Java type with multiple storage formats | Specify `JdbcType`/handler per contract |
| Multiple meanings sharing `String` | Consider value objects or local declarations |
| Need to switch handler per request | Redesign data/Mapper, do not mutate registry at runtime |

Registering multiple handlers for the same pair can let one choice overwrite another depending on load order. Never rely on package scan order or accidental initialization order as a stable business selection API.

## 12. Avoid Overly Broad Handler Changes on Common Types

A handler for `String` can affect huge numbers of properties: product names, notes, transaction codes, addresses, and other text.

If a handler trims whitespace, lowercases, encrypts, or decrypts every `String`, columns outside that rule can be silently corrupted.

Before registering for a common type, verify:

1. Do all properties matching that type pair genuinely need the same rule?
2. Are there columns requiring data to remain verbatim?
3. Are built-in handlers or other registrations handling the same pair?
4. Do `Map`/`Object` reads follow a different path?
5. Which Mappers in the same `Configuration` will be affected?

A value object like `EmailAddress` narrows scope naturally. A local declaration handles exceptions without changing the global rule for every `VARCHAR`.

That does not mean you must always invent a new value object. Balance model clarity against configuration clarity rather than creating classes solely to save a few XML attributes.

## 13. Unclear JavaType and Map Results

With a concrete JavaBean, getters/setters tell MyBatis the property's type. With a parameter `Map` holding a null value, that information may be insufficient to select a custom handler without extra declarations.

Where needed, explicitly declare:

```xml
#{email,
  javaType=com.example.contact.EmailAddress,
  jdbcType=VARCHAR,
  typeHandler=com.example.contact.EmailAddressTypeHandler}
```

This example assumes the `Map` has key `email` and a matching value contract.

The read side is similar: `resultType="java.util.Map"` does not declare that column `contact_email` must become `EmailAddress`. If a property needs a specialized type, an explicit DTO/`resultMap` is usually far easier to control than expecting MyBatis to infer business types from column names.

Registering a handler does not alter schema, turn every `String` from JDBC into `EmailAddress`, or create missing Java properties on the target object.

## 14. Verifying Actual Registration

The snippets below are application testing guidelines, assuming schema, Mapper, and test framework are prepared.

### 14.1. Inspecting the registry of the right Configuration

```java
org.apache.ibatis.type.TypeHandler<EmailAddress> forVarchar =
    configuration.getTypeHandlerRegistry().getTypeHandler(
        EmailAddress.class,
        org.apache.ibatis.type.JdbcType.VARCHAR
    );

org.apache.ibatis.type.TypeHandler<EmailAddress> withoutJdbcType =
    configuration.getTypeHandlerRegistry().getTypeHandler(
        EmailAddress.class,
        null
    );

assertInstanceOf(EmailAddressTypeHandler.class, forVarchar);
assertInstanceOf(EmailAddressTypeHandler.class, withoutJdbcType);
```

The example reflects the annotation-based registration chosen in the lesson. If the application intentionally uses local contracts or another pair registration, registry assertions must reflect that real setup.

Inspecting the registry does not prove statements use the right types and bindings, so Mapper tests are still required.

### 14.2. Write–read-back of a value

```java
ContactRow input = new ContactRow();
input.setId(10L);
input.setContactEmail(EmailAddress.of("an.nguyen@example.test"));

assertEquals(1, mapper.insert(input));

ContactRow actual = mapper.findById(10L);
assertNotNull(actual);
assertNotNull(actual.getContactEmail());
assertEquals(
    "an.nguyen@example.test",
    actual.getContactEmail().getValue()
);
```

To verify reads actually traverse JDBC, use a session/cache lifecycle suitable for the test rather than inspecting the pre-populated `input` object.

### 14.3. Nullable and neighboring mappings

Include cases where:

- `contact_email` is SQL NULL, yielding a `null` `EmailAddress` property.
- Non-conforming data triggers the chosen read response rather than becoming a dummy value.
- An ordinary `String` property preserves its data verbatim.
- Columns with local custom handlers use those exact choices.
- Every factory needing the handler is configured properly.
- No two handlers compete for the same pair depending on load order.

Testing a handler solely by calling `setNonNullParameter` directly with mock JDBC does not prove the registry or `resultMap` actually selects it. Unit tests verify the conversion algorithm; integration tests verify configuration wiring and the driver.

## 15. Diagnosis Workflow When a Handler Is Not Selected

1. Identify which `SqlSessionFactory`/`Configuration` runs the statement.
2. Check whether the handler class is actually registered or specified locally.
3. Identify the Java type seen by the parameter/result mapping.
4. Identify whether `JdbcType` is declared or left unspecified.
5. Check whether annotations and the concrete registration create the expected lookup key.
6. Check for competing handlers on the same pair or local overrides.
7. Check both write and read paths, including statements returning `Map`/`Object`.
8. Run a small integration case to observe actual data.

Symptom table:

| Symptom | What to Inspect |
| --- | --- |
| Annotated class never gets called | Not registered/scanned in the active configuration |
| Writes properly, reads wrong type | Target/`resultMap` type and registration without `JdbcType` |
| Fails only when value is null | Missing parameter type info or incompatible JDBC null policy |
| Adding new handler changes old sites | Duplicate registration pair or overly broad scope |
| One datasource works, another fails | The two factories do not share registration |
| `EmailAddress` handler exists yet `Map` holds `String` | Result type does not declare `EmailAddress` |
| `includeNullJdbcType` fails to fix `NOT NULL` error | Confusing lookup key with data value |
| Other `String` fields get transformed | Handler registered more broadly than business rule |

Do not globally change a common type just to make one special case work. Pick a scope matching the contract and verify any sites that could be affected.

## 16. Practice Exercises

### Exercise 1: choose scope

A column stores a country code as a `CountryCode` value object, and all `CountryCode` columns across the app use the same `VARCHAR` representation. Choose a registration method and explain when local specification is still required.

### Exercise 2: two formats for one type

`Money` is stored in a `DECIMAL` column and a `BIGINT` column in minor units. Propose the type/handler information to specify and how to test cases where `resultMap` omits `JdbcType`.

### Exercise 3: null in two senses

Explain how `includeNullJdbcType=true` differs from a null email parameter and a nullable column. Write one registry check and one write–read SQL NULL case to separate the two contracts.

### Exercise 4: avoid affecting ordinary Strings

A JSON field is represented as `String`, while many other fields are plain text. Choose a way to apply the handler only to JSON and write checks ensuring ordinary names/notes remain untouched.

### Exercise 5: multiple factories

An application has two `SqlSessionFactory` instances. A handler was registered on only one `Configuration`, yet Mappers on both need it. Identify the root cause and how to verify each configuration without mutating the registry during active requests.

## 17. Key Takeaways

TypeHandler registration must align Java type, `JdbcType` information, and scope of use. Annotations supply metadata; actual configuration determines which registry holds the handler, while local mappings declare choices right at the point of use.

Distinguish null lookup metadata from SQL NULL, avoid competing or overly broad handlers on common types, and verify both directions through the exact Mapper and factory. Clear scope ensures conversion rules apply only where intended without spilling into unrelated data.
