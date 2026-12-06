# Registering typeHandlers and Scope of Application

## Lesson Objectives

A Java property and an SQL column do not always share the same representation. For instance, an application uses enum `TicketStatus.NEW`, while the DB stores code `N`. MyBatis needs a rule to convert the enum to a code when writing and convert the code back to the enum when reading. The component enforcing that rule is a **TypeHandler**.

In the **Configuration** chapter of the **MYBATIS** module, this lesson focuses on registering TypeHandlers and determining their scope of impact. This lets Java applications keep control over SQL authoring while mapping parameters and results consistently. This knowledge bridges configuration with Mappers, `resultMap`, dynamic SQL, transactions, cache, batching, and Spring Boot integration in upcoming topics.

After this lesson, you will be able to:

- Explain how a TypeHandler is used on the write path and the read path.
- Register via XML, package scanning, or Java configuration.
- Distinguish registering in the registry from specifying a handler for a specific mapping.
- Identify the roles of `javaType`, `jdbcType`, `@MappedTypes`, and `@MappedJdbcTypes`.
- Handle `NULL`, invalid codes, and multiple storage representations for the same Java type.
- Test scope of impact before applying a handler across an entire configuration.

## 1. Where Does TypeHandler Participate?

A TypeHandler is the bridge between Java types and JDBC. It does not replace SQL queries and does not decide which rows are read or updated.

```mermaid
flowchart LR
    A[Java value] --> B[TypeHandler: parameter binding]
    B --> C[PreparedStatement]
    C --> D[Database]
    D --> E[ResultSet or CallableStatement]
    E --> F[TypeHandler: reading value]
    F --> G[Java value]
```

Two primary usage directions:

| Direction | Example | Handler's Work |
| --- | --- | --- |
| Java → JDBC | Bind `TicketStatus.NEW` to a VARCHAR column | Converts to `N`, calls appropriate JDBC setter |
| JDBC → Java | Read `N` from a VARCHAR column | Reads string, converts to `TicketStatus.NEW` |

MyBatis already includes handlers for common types such as strings, numbers, dates/times, and enums. Only write a custom handler when the representation or conversion rule genuinely differs from built-in handlers.

For example, `BigDecimal` with a `DECIMAL` column normally does not need a custom handler just to store money. Calculation rules, scale, and rounding still must be designed in the proper place rather than assumed to be solved by registering a TypeHandler.

## 2. Registry and Configuration Scope

### 2.1. TypeHandlerRegistry Stores Type Relationships

Each `Configuration` object owns a `TypeHandlerRegistry`. The registry helps MyBatis pick a handler based on Java type, JDBC type, and available mapping metadata.

You can picture a registered relationship like this:

```text
Java type: TicketStatus
JDBC type: VARCHAR
Handler: TicketStatusTypeHandler
```

This registration means the handler is a candidate when MyBatis needs to convert that pair of types. It does not mean the handler is chosen by column name `status` or inspects data contents to guess business intent.

### 2.2. "Global" Means Across the Relevant Configuration

In this lesson, **global** registration means registering into the registry of a `Configuration`. Mappers belonging to that configuration can be affected when matching type mappings occur.

This does not mean:

- Every `SqlSessionFactory` in the JVM automatically receives the handler.
- A handler automatically applies to every column with the same name.
- Every VARCHAR column is converted into the enum.
- A handler lives only for one session or one transaction.

Two factories with two independent configurations must each be configured accordingly if they should share the same rule. Sessions opened from one factory normally share its configuration and the handlers configured on that factory.

Because a handler can be used concurrently across sessions, design it without mutable per-request state. Never store connections, in-flight parameters, or the current user in handler fields.

## 3. Example: Enum Stored as a Code in VARCHAR

### 3.1. Data Model

Suppose the application tracks tasks using an enum:

```java
package example.ticket;

public enum TicketStatus {
    NEW("N"),
    IN_PROGRESS("P"),
    DONE("D");

    private final String databaseCode;

    TicketStatus(String databaseCode) {
        this.databaseCode = databaseCode;
    }

    public String getDatabaseCode() {
        return databaseCode;
    }

    public static TicketStatus fromDatabaseCode(String code) {
        for (TicketStatus status : values()) {
            if (status.databaseCode.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Invalid status code: " + code);
    }
}
```

Illustrative table:

```sql
CREATE TABLE ticket (
    id BIGINT PRIMARY KEY,
    status VARCHAR(1)
);
```

The `status` column allows NULL in this example so we can observe full null behavior. If business rules forbid null statuses, add `NOT NULL` and proper input validation.

Do not use `ordinal()` as a storage code just because it produces an integer. Reordering enum constants silently alters the meaning of stored data. Explicit storage codes decouple DB representation from enum declaration order.

### 3.2. Handler Implementation

```java
package example.ticket.type;

import example.ticket.TicketStatus;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(TicketStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public final class TicketStatusTypeHandler
        extends BaseTypeHandler<TicketStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            TicketStatus parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getDatabaseCode());
    }

    @Override
    public TicketStatus getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public TicketStatus getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public TicketStatus getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private TicketStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        try {
            return TicketStatus.fromDatabaseCode(code);
        } catch (IllegalArgumentException ex) {
            throw new SQLException("Unable to convert status code", ex);
        }
    }
}
```

The handler implements all three read paths so behavior does not depend on whether values are fetched by column name, column index, or callable statement output parameter.

With `getString`, SQL NULL is returned as Java `null`; the example checks that string directly. When using primitive getters like `getInt`, check `wasNull()` to distinguish SQL NULL from `0`.

The handler does not silently turn empty strings, whitespace, or unknown codes into `NEW`. Those differ from NULL and require an explicit policy. Here, an unknown code fails the read operation so corrupt data is never hidden.

## 4. Registering via XML

### 4.1. Declaring by Handler Class

Add the following element to MyBatis configuration:

```xml
<typeHandlers>
    <typeHandler handler="example.ticket.type.TicketStatusTypeHandler" />
</typeHandlers>
```

This is a snippet inside `mybatis-config.xml`, not a standalone Mapper XML file. In XML configuration order, `typeHandlers` sits after `typeAliases` if present, and before object factories, plugins, environments, or mappers.

With the example class, MyBatis uses `@MappedTypes` and `@MappedJdbcTypes` metadata during registration. The generic `BaseTypeHandler<TicketStatus>` also provides useful type information for registration paths supporting type inference; annotations make intent explicit.

### 4.2. Declaring javaType and jdbcType Explicitly

You can also constrain the type pair directly in XML:

```xml
<typeHandlers>
    <typeHandler
        javaType="example.ticket.TicketStatus"
        jdbcType="VARCHAR"
        handler="example.ticket.type.TicketStatusTypeHandler" />
</typeHandlers>
```

This is an alternative illustrating explicit registration. You do not need both snippets to use one handler.

When specifying a concrete `jdbcType` in registration, verify whether read mappings that omit `jdbcType` can locate the handler under the selection policy. Do not assume all registration paths produce the exact same registry keys just because they reference the same annotated class.

To guarantee stable behavior for an important result mapping, specify `jdbcType` and handler directly at that result mapping rather than relying on inference.

### 4.3. Package Scanning

```xml
<typeHandlers>
    <package name="example.ticket.type" />
</typeHandlers>
```

Package scanning reduces listing individual classes, yet ties configuration to whichever handlers happen to be packaged in that package. Discovered handlers must provide sufficient type metadata to register properly.

Dedicate a clean package to handlers and avoid scanning a broad package containing experimental implementations. Adding a new class into a scanned package can alter the registry without touching XML.

If two handlers compete for the same type pair, never rely on package-scan order to pick the business handler. Use specialized Java types, explicit declarations, or per-mapping specification.

## 5. Registering via Java Configuration

With Java configuration, register before finishing bootstrap and putting the factory into service:

```java
Configuration configuration = new Configuration(environment);

configuration.getTypeHandlerRegistry()
    .register(TicketStatusTypeHandler.class);

configuration.addMapper(TicketMapper.class);

SqlSessionFactory factory = new SqlSessionFactoryBuilder()
    .build(configuration);
```

This assumes `environment` already holds a suitable DataSource and TransactionFactory and classes are imported. The handler class carries annotations as in the example, so the registry has type metadata for registration.

Order matters: configuring the registry before loading Mappers needing handler lookup prevents mappings from being built against incomplete configuration. Never register additional handlers arbitrarily while other threads are actively using the factory.

You can register a type pair with an instance:

```java
configuration.getTypeHandlerRegistry().register(
    TicketStatus.class,
    JdbcType.VARCHAR,
    new TicketStatusTypeHandler()
);
```

This is an alternate registration method, not a required follow-up after class registration. When specifying an explicit type pair, pay attention to lookups without `jdbcType`; a local mapping with an explicit handler removes that ambiguity.

Java code lets the application instantiate handlers with configuration dependencies, though not every handler-instantiation path performs dependency injection. Class-name registration in plain MyBatis requires a compatible constructor; passing a service or configuration into a handler requires explicitly managing instance creation.

## 6. Scope of javaType, jdbcType, and Annotations

### 6.1. javaType Identifies the Java-Side Type

`javaType="example.ticket.TicketStatus"` refers to the type of the converted value. It does not mean the column must be named `ticket_status` or the table named `ticket`.

Registering a handler for a broad type like `String` can affect every matching string mapping across the configuration. A rule valid only for status codes should not be registered globally for emails, usernames, and descriptions.

When one data meaning needs custom rules while sharing a basic type, consider creating a dedicated Java type such as `CustomerCode` or `Money` rather than altering the global handler for `String` or `BigDecimal`.

### 6.2. jdbcType Identifies the JDBC Representation Family

`JdbcType.VARCHAR` is the JDBC type used for registration or mapping. It is not a column name and does not fully describe every DB-specific data type.

A JSON column, domain type, or extension-provided type may require driver-specific rules. Simply writing `jdbcType=VARCHAR` does not guarantee every DB accepts that binding path.

Furthermore, the `jdbcType` parameter passed into a handler is not guaranteed to be non-null along every invocation path. In the example, `setNonNullParameter` explicitly calls `setString`, so it does not depend on reading that parameter.

### 6.3. Two Distinct Meanings of the Word null

`includeNullJdbcType=true` is frequently misunderstood. It pertains to **the registry lookup key when no jdbcType is specified**, not "automatically turn SQL NULL into an enum" or "allow the column to accept NULL."

| Situation | Meaning |
| --- | --- |
| Registry lookup with no jdbcType specified | Look up handler by Java type without a specific JDBC key |
| Java parameter value is null | Must bind SQL NULL with an appropriate JDBC type |
| Result column is SQL NULL | Handler must return the Java value per contract, here null |

These three situations must be handled separately. Registration annotations do not replace null-handling code inside the handler or table constraints.

### 6.4. Why Is includeNullJdbcType Useful on Reads?

In a result mapping, MyBatis may know the Java property type without an explicit `jdbcType` declaration. Consequently, registering only for `(TicketStatus, VARCHAR)` does not directly cover the `(TicketStatus, unspecified JDBC)` key.

With annotation-based registration in the example, `includeNullJdbcType=true` enables lookup when JDBC type is unspecified. In some situations the registry can still resolve a single unique handler for a Java type, yet you should not depend on that when multiple candidates exist.

Verify the actual registration and mapping paths. Whenever a column must follow a specific rule, specify `typeHandler` explicitly on that column mapping.

## 7. Specifying a Handler for One Parameter or One Result

### 7.1. SQL Parameter with Its Own Handler

```xml
INSERT INTO ticket (id, status)
VALUES (
    #{id},
    #{status,
      javaType=example.ticket.TicketStatus,
      jdbcType=VARCHAR,
      typeHandler=example.ticket.type.TicketStatusTypeHandler}
)
```

Here the handler is chosen specifically for parameter mapping `status`. `jdbcType=VARCHAR` also clarifies the SQL type when the Java value is null.

With `BaseTypeHandler`, null values go through the base class's null-binding path; `setNonNullParameter` handles non-null values. If the application wants to store a sentinel instead of null, that is a separate policy that must be designed explicitly—never assume `setNonNullParameter` will receive null.

### 7.2. Result Mapping with Its Own Handler

```xml
<resultMap id="ticketResult" type="example.ticket.Ticket">
    <id property="id" column="id" />
    <result property="status"
            column="status"
            javaType="example.ticket.TicketStatus"
            jdbcType="VARCHAR"
            typeHandler="example.ticket.type.TicketStatusTypeHandler" />
</resultMap>
```

This specification applies to mapping that column into that specific property. It does not turn the handler into a default for other Mappers.

In annotation-based Mappers, equivalent options exist such as the `typeHandler` attribute on `@Result`. The principle stays the same: distinguish broad registry registration from local selection on a mapping.

### 7.3. One Java Type with Two Storage Formats

Suppose new tables store `N`, `P`, `D`, while a legacy table stores enum names `NEW`, `IN_PROGRESS`, `DONE`. Registering a code handler as default for `TicketStatus` cannot tell which format each table uses, because both columns may be VARCHAR.

For the column storing enum names, specify MyBatis's enum-name handler on that exact mapping:

```xml
<result property="status"
        column="status_name"
        javaType="example.ticket.TicketStatus"
        jdbcType="VARCHAR"
        typeHandler="org.apache.ibatis.type.EnumTypeHandler" />
```

On the write path, specify correspondingly:

```xml
#{status,
  javaType=example.ticket.TicketStatus,
  jdbcType=VARCHAR,
  typeHandler=org.apache.ibatis.type.EnumTypeHandler}
```

`EnumTypeHandler` is a built-in handler using enum constant names. This example requires DB values to match enum constant names; it does not read `N` under the custom handler's rules.

These two snippets illustrate mappings for a legacy table without changing the single-`status`-column `ticket` table in the main example. When allowing multiple storage formats, control **both reads and writes** so neither writes data the other side cannot decode.

## 8. Mapper Example Using Global Registration

### 8.1. JavaBean and Interface

```java
package example.ticket;

public class Ticket {
    private Long id;
    private TicketStatus status;

    public Ticket() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public TicketStatus getStatus() {
        return status;
    }

    public void setStatus(TicketStatus status) {
        this.status = status;
    }
}
```

```java
package example.ticket;

import org.apache.ibatis.annotations.Param;

public interface TicketMapper {
    int insert(
        @Param("id") long id,
        @Param("status") TicketStatus status
    );

    Ticket findById(@Param("id") long id);
}
```

### 8.2. Mapper XML

This snippet assumes the handler was registered via annotations as in Section 4.1 or Section 5 and the Mapper is loaded in the same configuration:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.ticket.TicketMapper">
    <resultMap id="ticketResult" type="example.ticket.Ticket">
        <id property="id" column="id" />
        <result property="status"
                column="status"
                javaType="example.ticket.TicketStatus"
                jdbcType="VARCHAR" />
    </resultMap>

    <insert id="insert">
        INSERT INTO ticket (id, status)
        VALUES (
            #{id},
            #{status,javaType=example.ticket.TicketStatus,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="ticketResult">
        SELECT id, status
        FROM ticket
        WHERE id = #{id}
    </select>
</mapper>
```

The Mapper omits `typeHandler` at each spot because the type pair is resolved via the registry. Declaring types explicitly here keeps the example easy to trace and avoids relying on type inference across `@Param` map wrappers.

### 8.3. Read and Write Flow

Inside a session using application-managed transactions:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        TicketMapper mapper = session.getMapper(TicketMapper.class);
        mapper.insert(101L, TicketStatus.NEW);
        Ticket ticket = mapper.findById(101L);

        if (ticket == null || ticket.getStatus() != TicketStatus.NEW) {
            throw new IllegalStateException("Conversion result mismatch");
        }

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

The snippet assumes the factory is configured with the data source, table, handler, and Mapper, with types imported properly. It illustrates the conversion flow rather than replacing full bootstrap code.

When writing, the handler converts `NEW` to `N`. When reading the status column, the handler converts `N` back to `NEW`. SQL and bound parameters remain separated without needing string interpolation of enum values via `${...}`.

Reading back within the same session helps verify the flow, yet integration tests should also read in a fresh session and inspect the physical value stored in the DB. Caching must not mask conversion or commit bugs.

## 9. How Does MyBatis Select a Handler?

You can follow this mental checklist when inspecting a mapping:

1. **Is a handler explicitly specified?** If so, inspect the exact class and types supplied by that mapping.
2. **What is the actual Java type?** It may be inferred from a property, parameter mapping declaration, or runtime value depending on the processing path.
3. **Is a JDBC type specified?** This affects the lookup key and null binding.
4. **Does the right Configuration's registry have a matching entry?** Check exact keys and unspecified-JDBC lookup support.
5. **Are multiple rules competing?** If so, disambiguate with a local mapping or separate data types.

The registry looks up matching type pairs and can use unspecified-JDBC entries or unique-candidate resolution in supported cases. Do not treat this mental checklist as a complete specification of every internal branch for enums, unknown types, or auto-mapping.

In particular, a `Map<String, Object>` carries less static type information than a JavaBean with typed properties. When data types are ambiguous, declaring `javaType`, `jdbcType`, or `typeHandler` at critical sites reduces reliance on inference.

Handler selection is not driven by column business names. Two `status` columns in different tables will not automatically pick different rules if the registry sees the same Java and JDBC types.

## 10. Scope in Spring Boot and Multi-Factory Applications

In Spring Boot integration, applications can register handlers via package scanning or customizer configuration. What matters is checking the final registry of the factory that the Mapper actually uses.

A handler existing on the classpath or declared as a bean does not automatically prove it joined the right `SqlSessionFactory` across all configurations, especially when an app creates multiple factories manually.

With multiple data sources:

- Identify which factory owns each Mapper.
- Register needed handlers into the corresponding factory's configuration.
- Check whether each DB uses the same or different data representations.
- Keep one clear component responsible for configuring each factory's registry.

Never place handler registration inside individual service calls. The registry belongs to configuration, whereas transactions and sessions belong to execution context; these are different scopes.

Handlers should also not run side queries or network calls just to translate a basic code. Doing so makes mapping unpredictable, inflates query counts, and couples data mapping to external state. When translation requires business logic or extra data loading, handle it at a more appropriate layer.

## 11. Testing Conversion Behavior and Scope of Impact

### 11.1. Data Cases to Cover

| Case | Expected Result in Example |
| --- | --- |
| Write `TicketStatus.NEW` | DB stores `N` |
| Read `P` | Java receives `IN_PROGRESS` |
| Write null status | Binds SQL NULL with appropriate JDBC type |
| Read SQL NULL | Java receives null |
| Read code `X` | Fails conversion; does not silently default to another status |
| Read empty string if DB permits | Handled per invalid-code policy, distinct from null |
| Another column with Java type String | Does not accidentally pick up TicketStatus's handler |

For DBs with special empty-string semantics, verify actual DB and driver behavior before claiming all states above are distinguishable.

### 11.2. Verify Both Directions

Checking only the enum after reading is not enough. Verify the physical value written to the DB to avoid cases where both directions share a broken rule that happens to round-trip.

A meaningful integration test can:

1. Write `DONE` via the Mapper and commit.
2. Directly verify the DB column contains `D`.
3. Open a new session and confirm the read result is `DONE`.
4. Insert an invalid code into test data and confirm the Mapper throws an error.
5. Check a local mapping using enum names to confirm it is not unintentionally overridden by the code rule.

Unit tests can verify code-conversion helpers or JDBC setter/getter interactions, while testing against a real DB/driver confirms null binding, column types, and actual read paths.

### 11.3. Batching and Conversion Errors

Handlers do not manage commit or rollback. When parameter binding fails, the application must still manage the transaction per its active strategy.

With batching, do not assume every conversion error waits until flush: converting Java values for binding can happen while accumulating commands, whereas DB errors may appear during batch execution. Test both when errors surface and rollback of related operations.

## 12. Common Errors

| Symptom | What to Check |
| --- | --- |
| Enum stored as name instead of code | Is the custom handler registered or specified at the parameter mapping? |
| Write succeeds yet read fails | Does result mapping use the same rule, javaType, and jdbcType? |
| Handler not found on read | Registration path, unspecified-JDBC lookup, includeNullJdbcType, and local mapping |
| Only one factory uses the right handler | Were the other factories' registries configured? |
| Strings in many columns converted unexpectedly | Registered too broadly for String or another basic type |
| Null value causes JDBC error | Parameter `jdbcType`, null policy, and driver |
| Bad code turned into a default status | Decode logic is masking corrupt data |
| Behavior changes when adding a handler | Competing type pairs or dependence on registration/scan order |
| Works singly, fails concurrently | Handler holds mutable state across invocations |

When troubleshooting, inspect the selected handler class, Java/JDBC types, and active Mapper. Avoid logging sensitive data just to prove a handler ran.

## 13. Self-Check Exercises

### Exercise 1 — Identifying Scope

A handler for `TicketStatus` and VARCHAR is registered on Factory A. Factory B has an independent configuration using the same Mapper interface. Does B automatically inherit the handler?

**Suggested Answer:** not simply by sharing the interface. Register the handler in B's configuration or specify it explicitly in mappings loaded by B, then verify actual behavior.

### Exercise 2 — Distinguishing Two Kinds of Null

Explain why `includeNullJdbcType=true` does not replace `jdbcType=VARCHAR` on a nullable Java parameter.

**Suggested Answer:** the annotation attribute relates to registering a lookup key when no JDBC type is specified, whereas `jdbcType` on a parameter mapping helps bind a null value with the right SQL type. They solve two different problems.

### Exercise 3 — Choosing a Narrow Scope

One table stores enum names while another stores one-character codes. Both use `TicketStatus`. Should you register two handlers for the same type pair and expect table names to choose between them?

**Suggested Answer:** no. The registry does not select by table name. Specify the handler per parameter/result mapping or introduce distinct Java types so rules remain unambiguous.

### Exercise 4 — Catching Data-Masking Bugs

A handler returns `NEW` whenever it encounters any unrecognized code. What happens if the DB contains a bad code from manual entry or another app version?

**Suggested Answer:** corrupt data is disguised as a valid state, risking silent business errors. Establish an explicit unknown-code policy; the lesson example fails conversion cleanly.

## 14. Key Takeaways

Registering a TypeHandler declares a conversion rule in a configuration's registry. Specifying `typeHandler` on a parameter or result picks the rule for one concrete mapping. The broader the scope, the more thoroughly you must verify all data potentially affected.

Start from **Java type, JDBC type, DB representation, and null policy**, then pick the registration scope. Testing both physical stored values and returned Java objects lets you apply TypeHandlers consistently without unexpectedly altering other Mappers.