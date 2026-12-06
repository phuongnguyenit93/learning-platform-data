# Customizing the SQL Language with LanguageDriver

MyBatis gives Java applications direct control over writing SQL, then uses Mappers, `SqlSession`, `resultMap`, and `TypeHandler` to unify parameter passing and result reading. SQL is usually written in XML or annotations, yet MyBatis does not force every project to use a single scripting syntax.

`LanguageDriver` is the extension point that turns an SQL script format into statement-building behavior MyBatis understands. It fits when a project needs a template language, a tightly scoped DSL, or a shared SQL representation convention. This extension point sits near SQL construction, unlike interceptors that act on execution steps happening later.

## 1. What Does `LanguageDriver` Change?

Suppose ordinary SQL is written as:

```xml
<select id="search" resultType="com.example.OrderSummary">
  SELECT id, total_amount
  FROM orders
  WHERE tenant_id = #{tenantId}
  <if test="status != null">
    AND status = #{status}
  </if>
</select>
```

The default XML driver understands tags like `<if>`, `<foreach>`, `<where>`, `<set>`, `<choose>`, and their parameter rules. A custom driver might accept another format, such as:

```text
orders.search
```

and translate that name into a controlled SQL template. A driver can also integrate a template engine, provided it preserves the MyBatis contract for parameters and resulting SQL.

`LanguageDriver` does not change the SQL dialect supported by the database. If the database does not understand an SQL syntax, choosing a new driver will not make that syntax valid. A driver can only translate an input into valid target SQL if it explicitly implements that translation logic.

## 2. Two Phases to Distinguish

```mermaid
flowchart TD
    A[XML mapper or annotation] --> B[LanguageDriver.createSqlSource]
    B --> C[SqlSource attached to MappedStatement]
    C --> D[SqlSource.getBoundSql with each call's parameters]
    D --> E[BoundSql: SQL, mappings, additional parameters]
    E --> F[Executor builds key and handles cache]
    F --> G[When needed: ParameterHandler binds parameters]
    G --> H[JDBC executes and ResultSetHandler maps]
```

### Statement Construction Phase

When MyBatis parses Mappers, the selected driver creates `SqlSource`. If a custom language needs to parse templates, validate syntax, or build an AST, this is normally the right place to perform reusable work.

Some syntax errors may surface immediately while building `SqlSessionFactory` or parsing mappers, depending on how the application initializes mappers. Do not claim all errors are guaranteed to be caught at startup if application initialization defers part of the work.

### Per-Invocation Processing Phase

`SqlSource.getBoundSql(parameterObject)` produces `BoundSql` according to the current call's parameters. With dynamic SQL, two calls to the same Mapper can yield different SQL or different parameter counts.

Therefore, `createSqlSource(...)` is not a callback for fetching the current tenant, current user, or per-request parameter values. Request-scoped data must flow through `BoundSql` construction or parameter binding, never frozen accidentally into a shared `SqlSource`.

## 3. Contract of the `LanguageDriver` Interface

The three main methods in MyBatis 3 are:

```java
public interface LanguageDriver {
    ParameterHandler createParameterHandler(
        MappedStatement mappedStatement,
        Object parameterObject,
        BoundSql boundSql
    );

    SqlSource createSqlSource(
        Configuration configuration,
        XNode script,
        Class<?> parameterType
    );

    SqlSource createSqlSource(
        Configuration configuration,
        String script,
        Class<?> parameterType
    );
}
```

| Method | Role |
|---|---|
| `createSqlSource(..., XNode, ...)` | Receives scripts coming from XML mapper structures |
| `createSqlSource(..., String, ...)` | Receives string scripts, typically from annotations |
| `createParameterHandler(...)` | Creates the parameter binder for the execution's `BoundSql` |

`parameterType` is type metadata supplied during statement construction. It is not the object holding current parameter values, nor should it be treated as proof that every call receives only a simple POJO. `@Param`, multiple parameters, or mapper settings can make the runtime input structure a map.

### 3.1. `SqlSource` and `BoundSql`

`SqlSource` represents how queries are generated for a mapped statement. `BoundSql` is the artifact for one concrete call, containing:

- SQL after applying dynamic logic.
- The ordered `ParameterMapping` list for binding.
- The parameter object.
- Additional parameters supporting dynamic SQL and any extra required values.

If a driver constructs `BoundSql` itself, it must keep these parts consistent. Generating SQL with three `?` placeholders and only two mappings is a driver bug, even if the SQL looks valid to the eye.

### 3.2. `ParameterHandler` Does Not Always Need Rewriting

A custom language can still translate input into standard MyBatis syntax and rely on `DefaultParameterHandler` via the XML driver. This usually reduces the amount of code you have to maintain.

Only customize parameter binding when the language has parameter semantics that standard mechanisms cannot satisfy. If the requirement is simply converting a Java type to JDBC, `TypeHandler` is generally better suited than rewriting `ParameterHandler`.

## 4. Built-in Drivers and Script Syntax

### `XMLLanguageDriver`

`XMLLanguageDriver` is the familiar driver when using XML mappers and MyBatis-style dynamic SQL. With annotations, dynamic SQL needs to be wrapped as a valid script:

```java
@Select({
    "<script>",
    "SELECT id, total_amount FROM orders",
    "WHERE tenant_id = #{tenantId}",
    "<if test='status != null'>",
    "  AND status = #{status}",
    "</if>",
    "ORDER BY id",
    "</script>"
})
List<OrderSummary> search(
    @Param("tenantId") long tenantId,
    @Param("status") String status
);
```

Comparison operators and special characters must follow XML escaping rules when inside XML scripts. Placing SQL in Java strings does not skip XML parsing of `<script>` content.

### `RawLanguageDriver`

`RawLanguageDriver` is intended for setups that reject dynamic XML script tags. Static SQL can still use `#{...}` for value binding. “Raw” here does not mean concatenating arbitrary values directly into SQL strings.

If a project only needs standard dynamic SQL, start with `XMLLanguageDriver`. A new syntax only pays off when it delivers concrete benefits outweighing learning, testing, and maintenance costs.

## 5. Example: A Strictly Scoped Template-Name DSL

This example builds a driver for a tiny language: the statement body is the template name `orders.search`. The name maps to developer-controlled SQL featuring a mandatory tenant, a mandatory status, and an optional minimum total amount.

This design has several intentional constraints:

- Does not accept arbitrary SQL from users.
- Does not parse general SQL syntax via string replacement.
- Does not support placing dynamic XML tags directly inside the DSL body.
- Reuses the XML driver for dynamic SQL and binding once a template is selected.

Restricting the language lets the example cover both XML and annotation paths completely without building a general-purpose SQL parser.

### 5.1. Java Driver

```java
package com.example.mybatis;

import org.apache.ibatis.builder.BuilderException;
import org.apache.ibatis.executor.parameter.ParameterHandler;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.SqlSource;
import org.apache.ibatis.parsing.XNode;
import org.apache.ibatis.scripting.LanguageDriver;
import org.apache.ibatis.scripting.xmltags.XMLLanguageDriver;
import org.apache.ibatis.session.Configuration;

public final class NamedOrderLanguageDriver implements LanguageDriver {
    private static final String ORDER_SEARCH_SCRIPT =
        "<script>"
            + "SELECT id, total_amount "
            + "FROM orders "
            + "WHERE tenant_id = #{tenantId, jdbcType=BIGINT} "
            + "AND status = #{status, jdbcType=VARCHAR} "
            + "<if test='minTotal != null'>"
            + "AND total_amount &gt;= #{minTotal, jdbcType=DECIMAL} "
            + "</if>"
            + "ORDER BY id"
            + "</script>";

    private final XMLLanguageDriver xml = new XMLLanguageDriver();

    @Override
    public SqlSource createSqlSource(
            Configuration configuration,
            String script,
            Class<?> parameterType) {

        String name = requireTemplateName(script);
        String expanded;

        switch (name) {
            case "orders.search":
                expanded = ORDER_SEARCH_SCRIPT;
                break;
            default:
                throw new BuilderException(
                    "Unknown named order template: " + name
                );
        }

        return xml.createSqlSource(
            configuration,
            expanded,
            parameterType
        );
    }

    @Override
    public SqlSource createSqlSource(
            Configuration configuration,
            XNode script,
            Class<?> parameterType) {

        if (!script.getChildren().isEmpty()) {
            throw new BuilderException(
                "Named order template must contain text only"
            );
        }

        return createSqlSource(
            configuration,
            script.getStringBody(),
            parameterType
        );
    }

    @Override
    public ParameterHandler createParameterHandler(
            MappedStatement mappedStatement,
            Object parameterObject,
            BoundSql boundSql) {

        return xml.createParameterHandler(
            mappedStatement,
            parameterObject,
            boundSql
        );
    }

    private static String requireTemplateName(String script) {
        if (script == null || script.trim().isEmpty()) {
            throw new BuilderException("Named order template is required");
        }
        return script.trim();
    }
}
```

The driver stores no per-call tenant or parameters in fields. Templates are constants, and dynamic SQL construction is delegated to `XMLLanguageDriver`.

When `minTotal` is null, the `SqlSource` built from this template generates a query without the total-amount condition. When `minTotal` has a value, the SQL includes the condition and corresponding mapping. No plugin is needed to patch SQL after the cache key has already been computed.

### 5.2. Using with Annotations and `@Lang`

```java
package com.example;

import java.math.BigDecimal;
import java.util.List;

import com.example.mybatis.NamedOrderLanguageDriver;
import org.apache.ibatis.annotations.Lang;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface OrderMapper {
    @Lang(NamedOrderLanguageDriver.class)
    @Select("orders.search")
    @Results({
        @Result(column = "id", property = "id", id = true),
        @Result(column = "total_amount", property = "totalAmount")
    })
    List<OrderSummary> search(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("minTotal") BigDecimal minTotal
    );
}
```

In this example, `OrderSummary` is a DTO with `id` and `totalAmount` properties accessible in a MyBatis-compatible way. `@Results` still handles result mapping normally; the driver only changes how the SQL script is interpreted and how the parameter handler is created per its contract.

`@Lang` is placed on the mapper method. It is not a mechanism for declaring all SQL templates across every mapper in the application as one language.

### 5.3. Using with XML Mappers

This is an alternative usage targeting a separate interface, for example `com.example.OrderXmlMapper` having a `search(...)` method with the same three `@Param`s above:

```xml
<mapper namespace="com.example.OrderXmlMapper">
  <resultMap id="orderSummary" type="com.example.OrderSummary">
    <id property="id" column="id"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="search"
          lang="com.example.mybatis.NamedOrderLanguageDriver"
          resultMap="orderSummary">
    orders.search
  </select>
</mapper>
```

Do not wrap the XML body above in `<script>`: the custom driver expects a plain-text template name. The driver itself builds the standard script to hand off to the XML driver.

Do not simultaneously declare two statements with the same namespace and ID in both XML and annotations expecting MyBatis to pick one automatically. In the example, the two mappers are named differently to show two independent choices.

## 6. Registering and Selecting Usage Scope

There are three common ways to choose scope.

### Selecting on Annotation Methods

Use:

```java
@Lang(NamedOrderLanguageDriver.class)
```

This is explicit when only a few statements use the new language.

### Selecting on XML Statements

Use the `lang` attribute with a fully qualified class name or a registered type alias:

```xml
<typeAliases>
  <typeAlias alias="namedOrders"
             type="com.example.mybatis.NamedOrderLanguageDriver"/>
</typeAliases>
```

Then the statement can use:

```xml
<select id="search" lang="namedOrders" resultMap="orderSummary">
  orders.search
</select>
```

`typeAliases` belongs inside MyBatis configuration, not arbitrarily inside mapper XML files. The alias must exist before any mapper referencing it is parsed.

### Setting the Default Driver in `Configuration`

MyBatis configuration supports:

```xml
<settings>
  <setting name="defaultScriptingLanguage"
           value="com.example.mybatis.NamedOrderLanguageDriver"/>
</settings>
```

Or configure via Java:

```java
configuration.setDefaultScriptingLanguage(
    NamedOrderLanguageDriver.class
);
```

Choose only one configuration method fitting how the application creates `Configuration`. In Spring Boot, the setting must reach the right `SqlSessionFactory`; creating a standalone `Configuration` object unused by the factory will not affect real mappers.

The example driver only understands the name `orders.search`. Making it the default for an application containing standard SQL statements would cause those statements to be rejected. This is why you should start with `@Lang` or `lang` in a narrow scope, and only set it as default when the new language truly governs the entire configuration scope.

A driver class must be instantiable by MyBatis under the active registration mechanism. When referencing the class name directly as in the example, a public class with a public no-arg constructor is appropriate. Do not assume simply registering an arbitrary Spring bean will make every MyBatis setup automatically select that driver.

## 7. Binding Semantics Must Be Preserved

A driver translating templates into standard syntax should clearly distinguish:

```text
#{value} → JDBC bound parameter
${value} → direct text substitution into SQL per processing context
```

### Data Values Use Binding

Example:

```sql
WHERE status = #{status}
```

The XML driver produces SQL with `?` and a matching `ParameterMapping`. The value is never concatenated directly into SQL text.

### Table Names, Column Names, and Keywords Are Not Bound Like Data

You cannot substitute `?` for a column name everywhere and expect the database to treat it as an identifier. If a DSL supports selectable sort fields, map business options onto an allowlist of permitted identifiers:

```text
CREATED_AT → created_at
TOTAL      → total_amount
```

Then use only fixed SQL strings controlled by developers. Never let a template engine insert raw user parameters as column names, expressions, or SQL clauses.

### Do Not Turn a Template Engine into a Value String Concatenator

A template engine may support very flexible interpolation expressions. If the driver renders every value into SQL text, the project loses parameter binding benefits and risks escaping bugs, number/date formatting mismatches, or SQL injection.

The driver should produce SQL structure and binding metadata. Data values continue passing through the appropriate parameter mechanism.

## 8. Relationship to Cache and Per-Request Context

One benefit of creating `BoundSql` through `SqlSource` is that final SQL and mappings can exist before the executor computes the cache key in the standard flow. However, this does not mean every custom driver is automatically cache-safe.

Incorrect example:

```text
Driver reads current tenant when createSqlSource is called.
Driver embeds that tenant into a shared SqlSource.
Subsequent requests reuse the first tenant's SqlSource.
```

Another incorrect example is a driver reading out-of-band state to alter JDBC values during binding after the cache key was already built from different input values. SQL running on a cache miss may work, while a cache hit returns results from the wrong context.

In the example driver:

- Tenant is an explicit input parameter.
- The SQL template always includes the tenant condition.
- The tenant value participates in binding and is visible to standard key generation via mappings.
- Tenant is never read from a mutable field inside the driver.

This keeps SQL, parameters, and cache keys consistent. The application must still source the tenant from an authenticated origin and enforce authorization policies. `LanguageDriver` does not replace the authorization layer.

If building dynamic `SqlSource` implementations yourself, ensure each invocation never mutates `BoundSql` or mapping lists used by another request. Per-execution result objects own isolated state; shared parsed structures should be immutable or properly synchronized.

## 9. Choosing `LanguageDriver` or Another Extension Point?

| Requirement | Usually suitable extension point |
|---|---|
| Writing a different template syntax to generate SQL | `LanguageDriver` |
| Using standard dynamic SQL with `if`/`foreach`/`where` | Built-in `XMLLanguageDriver` |
| Building SQL via Java methods | SQL provider or suitable SQL builder API |
| Converting enums, JSON, or identifier types to JDBC | `TypeHandler` |
| Measuring Mapper operation duration | `Executor` interceptor |
| Observing JDBC statement preparation or execution | `StatementHandler` interceptor |
| Changing result mapping rules for a query | `resultMap` or appropriate mapping configuration |
| Enforcing business authorization | Business layer and data-access policies |

Repeated SQL does not automatically call for inventing a new language. `<sql>`/`<include>`, SQL providers, or cleaner mapper design may already suffice. `LanguageDriver` makes sense when a project intends to change how SQL scripts are expressed and parsed across a significant scope.

If only a tiny transformation is needed, creating a custom DSL can make it harder for maintainers to find the real SQL. Weigh readability, searchability, code review, and IDE support against saved lines of code.

## 10. Common Design Mistakes

### Implementing Only One `createSqlSource` Overload Properly

A driver may work with `@Select` yet fail when selected in XML, or vice versa. The two overloads receive two different input forms. Support both per the published contract or explicitly reject unsupported forms.

The example driver channels both XML text and annotation strings into one handler; XML containing child tags is rejected to prevent the misconception that all XML dynamic SQL works inside this DSL.

### Treating External Templates as Arbitrarily Mutable Sources

If SQL templates live outside source code, define when templates are read, which version attaches to `SqlSource`, and how synchronization works across application instances. Editing a file on disk does not automatically recompile already-built `MappedStatement`s.

Hot-reloading templates also touches caching, parameter compatibility, and rollback when a template is broken. Do not add silent reload mechanisms to a production driver without an operational contract.

### Storing Current Parameters in Fields

Drivers are often reused across many statements or calls depending on configuration. Fields such as `currentTenant`, `currentParameters`, or a shared mutable string buffer can leak data across threads.

Keep configuration immutable and use isolated data for each `BoundSql` creation or each `ParameterHandler`.

### Creating Mappings Manually While Dropping Additional Parameters

If a driver generates dynamic SQL and introduces temporary values for loops or expressions, mappings must be able to resolve them. Delegating to the XML driver where possible avoids re-implementing these internal rules.

### Customizing Language While Silently Changing Results

A driver should not force callers to guess whether columns or DTOs change based on out-of-band state. Scripts need a clear contract covering selected columns and result types; `resultMap` or annotation mappings must align with the generated SQL.

## 11. Verifying a `LanguageDriver`

Verify at three layers, scaled appropriately to the language's scope.

### 11.1. Script Parsing Layer

- Valid and invalid template names.
- Empty strings, null, and whitespace.
- Both string input and `XNode` input paths.
- Unsupported tags or constructs are rejected cleanly.
- Type parameters are forwarded accurately to the delegated driver.

For the example driver, `orders.search` must be accepted, names absent from the catalog must be rejected, and XML containing `<if>` directly inside the DSL body must be rejected.

### 11.2. `BoundSql` Layer

Obtain `SqlSource` and call `getBoundSql(...)` with varying parameter sets. Check:

- Null `minTotal` generates SQL without the total-amount condition.
- Non-null `minTotal` creates a mapping for that condition.
- Mapping order is tenant, status, and then minTotal when present.
- No user-data values are concatenated verbatim into SQL.
- State from an earlier call never alters a subsequent call.

Do not compare insignificant whitespace if it carries no contract meaning. Focus on SQL structure and required mappings.

### 11.3. MyBatis and Database Integration Layer

Test real mappers through `SqlSession` or the Spring integration layer:

- Results map to the right types and columns.
- Null values with JDBC types are handled properly.
- Parameters containing special characters still bind cleanly.
- Two tenants or two filters do not receive each other's data when caching is active.
- Concurrent calls do not mix values.
- The driver is actually selected in the `SqlSessionFactory` used by the application.

Verification of a language should not stop at whether the final SQL string “looks right”. Binding, caching, and result mapping are all part of the complete behavior.

## 12. Application Principles

`LanguageDriver` is helpful when you need to change how SQL scripts are described or compiled. Its core contract is producing accurate `SqlSource` instances and suitable parameter binders; SQL must still be valid for the database, while `resultMap` and `TypeHandler` keep their own roles.

Start with a tightly scoped language, preferring to reuse standard dynamic SQL and binding mechanics wherever possible. Per-request data should flow through invocation parameters, while shared structures should avoid mutable state. A well-designed driver makes SQL generation easier to govern while keeping SQL, mappings, values, and cache consistent.
