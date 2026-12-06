# Comparing Calls via Mapper Proxy vs. String Statement ID

## 1. Two Calling Approaches, One Execution Foundation

In the MYBATIS module, applications actively write SQL and use MyBatis to map parameters and results back to Java objects. A registered statement can be accessed either through a Mapper method or via `SqlSession` APIs that take a string statement ID.

Via Mapper proxy:

```java
CustomerRow customer = session.getMapper(CustomerMapper.class)
        .findById(10L);
```

Via statement ID:

```java
CustomerRow customer = session.selectOne(
        "example.mybatis.CustomerMapper.findById",
        java.util.Collections.singletonMap("customerId", 10L));
```

Both calls can select the same `MappedStatement` and enter the same executor, JDBC, TypeHandler, result map, and caching machinery. The primary difference sits at the contract layer before execution: who chooses the ID, who packages the parameters, and who decides how results are adapted to the expected Java type.

This lesson belongs to the **Mapper** chapter and helps you distinguish the two calling paths to design application code, read binding errors, and switch between APIs without accidentally altering semantics.

After this lesson, you will be able to:

- Identify prerequisites for using Mapper proxies vs. statement IDs.
- Explain how MyBatis relates interfaces to statement metadata.
- Construct the right parameter object shape when calling `SqlSession` directly.
- Pick the right API for single-row, multi-row, or update operations.
- Keep session, transaction, and configuration boundaries consistent when comparing both approaches.

## 2. Statement ID Is an Identifier, Not SQL

With Mapper XML:

```xml
<mapper namespace="example.mybatis.CustomerMapper">
  <select id="findById" resultType="example.mybatis.CustomerRow">
    SELECT id, display_name, city, active
    FROM customer
    WHERE id = #{customerId}
  </select>
</mapper>
```

The full ID is:

```text
example.mybatis.CustomerMapper.findById
```

It combines the namespace with the statement's declared ID. When calling the session directly, this string is used to look up metadata in the current session's `Configuration`.

The following is not how you pass raw SQL to MyBatis:

```java
// Misuse of API: the first argument is interpreted as a statement ID.
session.selectOne("SELECT id FROM customer WHERE id = 10");
```

MyBatis searches for a registered statement bearing that string name rather than parsing the argument as a new SQL query.

In some situations, the registry can resolve a shortened name if unambiguous. However, always use the full ID when calling with strings. Short names like `findById` easily collide when multiple namespaces define statements with that name.

A statement ID is also not a type alias, Mapper filename, or Spring bean name. A file named `CustomerSql.xml` can still declare namespace `example.mybatis.CustomerMapper`; once loaded, statement identification relies on the namespace and internal ID.

## 3. What Extra Work Does the Mapper Proxy Do?

A Mapper interface can declare:

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerRow findById(@Param("customerId") long customerId);
}
```

The application does not manually write an implementation class `CustomerMapperImpl` just to forward calls to MyBatis. Once the interface is registered, `session.getMapper(...)` returns a proxy implementing that interface.

For a standard SQL-mapped method, the processing flow can be understood as:

1. The proxy receives the Java method and arguments.
2. Mapper metadata identifies the corresponding statement and command type.
3. MyBatis normalizes arguments into a parameter object, respecting `@Param`.
4. The method handler selects the session operation suited to the command and return type.
5. `SqlSession` forwards the request to the executor and execution components.
6. The result is adapted to the method contract if needed, then returned to the caller.

```mermaid
flowchart TD
    A[Application calls Mapper method] --> B[Mapper proxy and method metadata]
    B --> C[Select statement and normalize parameters]
    C --> D[SqlSession]
    E[Application passes statement ID and parameter object] --> D
    D --> F[MappedStatement and Executor]
    F --> G[JDBC or appropriate cache result]
    G --> H[Map result]
```

Not every method call on a proxy corresponds to an SQL statement. For instance, an interface's default method can execute Java code or call other methods; `Object` methods like `toString()` also have special handling. This lesson focuses on Mapper methods mapped to statements.

### Namespace, Inherited Methods, and Overloading

In the direct case, the statement typically has an ID formed by the interface's fully qualified name plus the method name. For a Mapper inheriting another interface, metadata lookup may inspect methods on parent interfaces; do not conclude every method always uses the child interface's namespace without inspecting actual declarations.

Do not use overloads differing only in parameter types expecting XML to distinguish them by full Java signature:

```java
// Do not design two statements relying solely on parameter type differences like this.
CustomerRow find(long id);
CustomerRow find(String code);
```

Parameter type names are not automatically appended to statement IDs. Names like `findById` and `findByCode` keep the contract clear and avoid identifier collisions.

## 4. Table of Responsibilities Comparison

| Aspect | Via Mapper Proxy | Via Statement ID |
| --- | --- | --- |
| Invocation style | Java method on interface | `selectOne`, `selectList`, `update`, etc. on session |
| Statement selection | Derived from interface/method metadata | Caller supplies ID string |
| Parameter contract | Method signature and `@Param` | Single parameter object prepared by caller |
| Return type contract | Method's Java return type | Session API and type accepted by caller |
| Renaming a method | Java tools assist updating call sites; XML still needs syncing | Scattered ID strings must be tracked separately |
| Registration requirement | Requires Mapper interface and suitable statement | Requires statement; corresponding interface not mandatory |
| Session/transaction | Uses the session backing the proxy | Uses the session receiving the direct call |
| SQL, result map, handlers | Uses loaded metadata | Uses loaded metadata |
| Runtime failure modes | Wrong namespace, statement, or mapping can still fail | Adds risk of ID typos and wrong parameter shape |

Mapper proxies strengthen Java-level checks: you cannot call a nonexistent method or pass the wrong argument count per signature and still compile normally. However, they do not make SQL and XML fully verified by the Java compiler.

The string path still has generic APIs, yet generics do not validate the actual runtime type of a result map. An assignment that compiles can still fail with a cast error or misshaped result at runtime.

## 5. The Most Important Difference: The Parameter Object

### 5.1. Multiple Arguments Are Bundled into One Input

Consider the method:

```java
java.util.List<CustomerRow> search(
        @Param("filter") CustomerFilter filter,
        @Param("limit") int limit);
```

MyBatis takes both Java arguments and builds a parameter structure containing names `filter` and `limit`, alongside generic names the binding mechanism provides. XML can use:

```xml
<if test="filter.active != null">
  AND active = #{filter.active}
</if>
LIMIT #{limit}
```

When calling by statement ID, the session lacks method-signature metadata to construct that structure automatically. The caller must prepare a matching parameter object:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("filter", filter);
parameters.put("limit", 20);

java.util.List<CustomerRow> rows = session.selectList(
        "example.mybatis.CustomerMapper.search", parameters);
```

You do not need to mimic every generic alias if SQL only references `filter` and `limit`. What must be preserved are the names, values, and paths that SQL metadata actually accesses.

If you pass `filter` directly instead of a map, XML looks for property `filter.active` on a structure different from the expected input. That is a parameter-shape error, not proof that the statement ID selects a different SQL query.

### 5.2. Single JavaBean Without @Param

If the signature is:

```java
java.util.List<CustomerRow> search(CustomerFilter filter);
```

With a standard single JavaBean, XML can read properties directly such as `#{city}`. When switching to calling the session directly, passing that JavaBean itself can serve as the equivalent input.

If `@Param("filter")` is added later, XML and direct callers must be updated in sync. The annotation changes the outer wrapper name seen by binding, not just readability.

### 5.3. Scalar Parameters Have Special Handling

For simple types with an appropriate TypeHandler, such as `Long` or `String`, MyBatis can take the value directly from the parameter object rather than accessing a JavaBean property by name in the placeholder.

Therefore, do not assert that a direct call passing `10L` will always fail just because SQL writes `#{customerId}`. In many simple scalar queries, it still works. However, that does not prove the parameter object matches the `@Param` structure identically, especially when SQL uses dynamic expressions or accesses additional properties.

To compare both calling paths cleanly, supply input matching the designed XML structure rather than relying on a scalar query that happens to work.

### 5.4. Bound Names Are Not String Concatenation

Both calling paths can use `#{...}` and `PreparedStatement`. Passing a statement ID as a string does not mean concatenating values directly into SQL.

Conversely, using a Mapper proxy does not automatically make a `${...}` fragment safe with untrusted input. Binding behavior is governed by SQL and metadata, not whether the caller chose a proxy or an ID string.

## 6. Differences in Receiving Results

### 6.1. Single Row vs. Multiple Rows

A proxy inspects the method return type to choose single-result or multi-result execution. When calling directly, the caller must pick the matching API:

```java
CustomerRow one = session.selectOne(statementId, parameters);
java.util.List<CustomerRow> many = session.selectList(statementId, parameters);
```

Do not simply change the receiving variable to `List<CustomerRow>` while keeping `selectOne(...)` expecting the API to switch to multi-row mode. `selectOne` has at-most-one semantics; if the query produces multiple objects, `TooManyResultsException` can occur.

On the single-result path, missing data normally returns `null`. Primitive Mapper return types cannot accept `null`; design SQL or return types accordingly. On the normal list path, missing data is represented by an empty list.

### 6.2. Optional and Map Involve Additional Conventions

A Mapper returning `Optional<CustomerRow>` can have its result wrapped by the method handler per MyBatis support. `session.selectOne(...)` does not return `Optional` just because the left-hand variable is typed that way; callers must wrap it themselves when using that API.

A Mapper returning `Map<String, Object>` does not automatically mean selecting multiple rows and keying them. If `@MapKey` is present, the method handler can use the `selectMap` path; direct callers must supply the key property explicitly:

```java
java.util.Map<Long, CustomerRow> byId = session.selectMap(
        statementId, parameters, "id");
```

The key must match the result property and data policy; rows with duplicate keys can overwrite one another in the map. You cannot switch between `selectList`, `selectOne`, and `selectMap` merely by changing the receiving variable type.

### 6.3. Data Updates

A Mapper method `int updateName(...)` normally returns affected row counts in standard execution mode. Direct calls using `session.update(id, parameters)` also return `int`.

Proxies also have rules converting update results to other supported return types, such as boolean representing whether any rows were affected. Do not assume direct session calls apply that conversion based solely on statement name.

Affected row count is not an auto-generated ID. When generated keys are configured, IDs are written back onto the parameter object per `keyProperty`/`keyColumn` and the configured key strategy.

## 7. Complete Example of Both Calling Paths

This example uses PostgreSQL and SQL `LIMIT`. A working application needs MyBatis, JDBC driver, DataSource, and configured factory; the snippets below focus on interface, XML, inputs, and calls.

### 7.1. Illustrative Data

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    city VARCHAR(100),
    active BOOLEAN NOT NULL
);

INSERT INTO customer (id, display_name, city, active)
VALUES
    (10, 'Nguyễn Minh An', 'Hồ Chí Minh', TRUE),
    (11, 'Trần Thu Hà', 'Hà Nội', TRUE),
    (12, 'Lê Đức Nam', 'Hồ Chí Minh', FALSE);
```

### 7.2. Result Class

```java
package example.mybatis;

public class CustomerRow {
    private Long id;
    private String displayName;
    private String city;
    private Boolean active;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 7.3. Criteria Object

```java
package example.mybatis;

public class CustomerFilter {
    private Boolean active;
    private String city;

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

`active=null` means do not filter by status, while `false` means filter for inactive customers. `city=null` means skip the city filter.

### 7.4. Mapper Interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerRow findById(@Param("customerId") long customerId);

    List<CustomerRow> search(
            @Param("filter") CustomerFilter filter,
            @Param("limit") int limit);

    int rename(
            @Param("customerId") long customerId,
            @Param("displayName") String displayName);
}
```

The `search` contract requires non-null `filter` and a positive `limit` within an appropriate bound. `rename` requires a valid name per application rules. Those checks belong in the request-handling/service layer before calling the Mapper or session directly.

### 7.5. Mapper XML

Place the resource at `mapper/CustomerMapper.xml` on the classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.CustomerMapper">
  <resultMap id="customerRowMap" type="example.mybatis.CustomerRow">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
    <result property="city" column="city"/>
    <result property="active" column="active"/>
  </resultMap>

  <select id="findById" resultMap="customerRowMap">
    SELECT id, display_name, city, active
    FROM customer
    WHERE id = #{customerId,jdbcType=BIGINT}
  </select>

  <select id="search" resultMap="customerRowMap">
    SELECT id, display_name, city, active
    FROM customer
    <where>
      <if test="filter.active != null">
        AND active = #{filter.active,jdbcType=BOOLEAN}
      </if>
      <if test="filter.city != null">
        AND city = #{filter.city,jdbcType=VARCHAR}
      </if>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>

  <update id="rename">
    UPDATE customer
    SET display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{customerId,jdbcType=BIGINT}
  </update>
</mapper>
```

The opening example used `resultType` to illustrate statement IDs concisely. In this complete version, an explicit result map translates `display_name` to `displayName` without depending on automatic column-name conversion settings.

In core configuration already having an environment/DataSource, load the resource with:

```xml
<mappers>
  <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

The namespace matches the interface, so loading the XML can register the corresponding interface. Do not merely place the file in resources and assume it is loaded.

### 7.6. Invoking Queries Both Ways

```java
package example.mybatis;

import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.session.SqlSession;

public final class CustomerCalls {
    private static final String NAMESPACE = "example.mybatis.CustomerMapper.";

    private CustomerCalls() {
    }

    public static CustomerRow findUsingProxy(SqlSession session, long id) {
        return session.getMapper(CustomerMapper.class).findById(id);
    }

    public static CustomerRow findUsingStatementId(SqlSession session, long id) {
        return session.selectOne(
                NAMESPACE + "findById",
                Collections.singletonMap("customerId", id));
    }

    public static List<CustomerRow> searchUsingProxy(
            SqlSession session, CustomerFilter filter, int limit) {
        return session.getMapper(CustomerMapper.class).search(filter, limit);
    }

    public static List<CustomerRow> searchUsingStatementId(
            SqlSession session, CustomerFilter filter, int limit) {
        Map<String, Object> parameters = new HashMap<>();
        parameters.put("filter", filter);
        parameters.put("limit", limit);
        return session.selectList(NAMESPACE + "search", parameters);
    }
}
```

These helpers accept a session from the caller and do not close it. Whoever opens the session owns its lifecycle and transaction. Organizing the code this way allows accurately comparing both calling layers without accidentally using different factories or transaction scopes.

Usage site:

```java
CustomerFilter filter = new CustomerFilter();
filter.setActive(true);
filter.setCity("Hồ Chí Minh");

try (SqlSession session = factory.openSession()) {
    List<CustomerRow> viaProxy = CustomerCalls.searchUsingProxy(
            session, filter, 10);
    List<CustomerRow> viaId = CustomerCalls.searchUsingStatementId(
            session, filter, 10);

    System.out.println(viaProxy.size());
    System.out.println(viaId.size());
}
```

With the sample data and no concurrent updates, both lists contain customer ID `10`. Do not use `List.equals(...)` to prove mapping equivalence if the DTO lacks an appropriate `equals` implementation; compare IDs and relevant fields directly.

Two consecutive calls on the same session can hit the cache. Receiving identical data does not prove two JDBC executions happened; control caching explicitly if the goal is observing SQL sent to the database.

### 7.7. Equivalent Updates Both Ways

Via proxy:

```java
int changed = session.getMapper(CustomerMapper.class)
        .rename(10L, "Nguyễn Minh An Updated");
```

Via ID:

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("customerId", 10L);
parameters.put("displayName", "Nguyễn Minh An Updated");

int changed = session.update(
        "example.mybatis.CustomerMapper.rename", parameters);
```

These are two alternative ways to invoke the same update, not a requirement to run both sequentially. With a plain Java session where auto-commit is off, the coordinator must commit when work succeeds or roll back on failure.

`changed` must be interpreted under the active executor mode. Under batching, statement queuing means final results are not necessarily available immediately after the call.

## 8. Registration Prerequisites Are Not Completely Identical

### 8.1. Proxy Requires MyBatis to Know the Interface

`session.getMapper(CustomerMapper.class)` requires the interface to be in the current configuration's Mapper registry. Merely having the `.class` file on the classpath is insufficient to retrieve a proxy from every factory.

Once you have a proxy, a method can still fail if its corresponding statement does not exist or is declared improperly. The two states—"Mapper is registered" and "method has a matching statement"—must be checked separately.

### 8.2. Statements Can Exist Without an Interface

For example, an XML resource using a domain namespace:

```xml
<mapper namespace="catalog.customer.read">
  <select id="findActive" resultType="example.mybatis.CustomerRow">
    SELECT id, display_name AS "displayName", city, active
    FROM customer
    WHERE active = TRUE
    ORDER BY id
  </select>
</mapper>
```

This is an illustrative Mapper fragment; in an actual file you still need the XML/DTD header and must load the resource. This namespace does not have to correspond to a Java interface.

Once the statement is registered, it can be called via:

```java
List<CustomerRow> rows = session.selectList(
        "catalog.customer.read.findActive");
```

You cannot simply write `session.getMapper(...)` for a nonexistent/unregistered interface expecting MyBatis to infer a contract from an arbitrary string namespace.

### 8.3. Annotations Also Create Statements

Annotated Mappers are another metadata source:

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface AnnotatedCustomerMapper {
    @Select("SELECT id, display_name, city, active "
            + "FROM customer WHERE id = #{customerId}")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "city", property = "city"),
        @Result(column = "active", property = "active")
    })
    CustomerRow findById(@Param("customerId") long customerId);
}
```

Once the annotated interface is registered, a statement like `example.mybatis.AnnotatedCustomerMapper.findById` can be invoked via session ID APIs. The string path is not exclusive to XML, nor are proxies exclusive to annotations.

Do not keep two independent declaration sources with the same ID expecting proxy and string paths to each pick a different source. Within the same configuration, both calling paths look up the same registered statement metadata.

## 9. What Stays the Same When Changing Calling Style

### 9.1. Transactions and Session Lifecycle

A proxy bound to a plain Java session does not create an entirely separate transaction per call. Calling by ID does not default to auto-commit simply because the interface is bypassed.

If both go through the same session, they share that session's transaction mechanics. Commit/rollback and closing belong to the unit-of-work boundary managed by the application or framework.

Do not store a Mapper proxy from a plain Java session in a singleton for use after the session closes. Do not share a `DefaultSqlSession` across threads. The string-calling path does not bypass these resource rules.

### 9.2. Caching

There is no separate query result cache just because a call goes through a Mapper proxy. The proxy may cache method-handling metadata, whereas SQL result caching belongs to executor/MyBatis cache mechanisms.

In standard executors, the cache key depends on statement ID, concrete SQL, parameter values, `RowBounds` pagination, and environment when applicable. Changing only the proxy/string calling layer does not by itself create a different cache key.

Two differently shaped inputs can still yield equivalent SQL and bound values, though that should not be assumed if dynamic expressions evaluate them differently. To conclude anything about caching, inspect `BoundSql` and actual runtime conditions.

When verifying actual SQL execution in comparisons, control both local cache and second-level cache. `session.clearCache()` clears local cache; it does not automatically flush every second-level cache in the application.

### 9.3. Executor and Batching

If the same session uses a batch executor, both proxy calls and direct update APIs undergo statement queuing. Switching from `mapper.rename(...)` to `session.update(...)` is not a way to force immediate execution inside a batch session.

Update counts and generated keys must be evaluated at flush/commit time per JDBC support. Do not check `rows == 1` as a final outcome without understanding the active batch mode.

### 9.4. SQL, TypeHandlers, and Result Maps

Given the same statement and equivalent input, both calling paths use identical data-conversion metadata. If a business type requires a TypeHandler, bypassing the proxy does not remove that requirement.

Similarly, missing indexes, excessive join rows, or incorrect column mappings still need fixing at the right layer. Proxies do not optimize SQL; statement IDs do not inherently make JDBC paths noticeably faster for every application.

## 10. Using Spring Boot and MyBatis-Spring

In Spring applications, Mapper beans are typically created by the integration layer and backed by `SqlSessionTemplate` to participate in the active transaction. This is a managed lifecycle, distinct from manually opening sessions and holding proxies.

You can use ID-based APIs through `SqlSessionTemplate` when design calls for it, while still respecting Spring-managed configuration and transactions. Do not manually call `factory.openSession()` inside a service and assume the new session shares the transaction of injected Mappers.

With Spring-managed session APIs, do not mechanically copy plain-Java `commit()`, `rollback()`, or `close()` calls; transactions and resources are coordinated per the integration contract. Boundaries normally sit at the service layer via Spring's transaction mechanism.

When multiple factories/DataSources exist, verify that both Mapper beans and direct session/template references point to the intended configuration. Comparing a proxy from factory A against a statement ID on factory B is no longer comparing two ways of accessing the same statement in the same context.

## 11. Choosing Calling Style by Context

### Prefer Mapper Interfaces in Stable Business Code

Interfaces provide clear method names, parameters, and return types, aiding code navigation and Java refactoring. They also let services declare dependencies on explicit data access contracts instead of embedding numerous ID strings.

However, renaming an interface or method requires updating matching XML/namespaces/IDs. Java refactoring tools do not guarantee updating every string inside external resources or configuration.

### Use Statement IDs When a Direct Need Is Clear

This path fits legacy integration code, an infrastructure layer with its own orchestration contract, or SQL resources organized without interfaces. When using it:

- Centralize full IDs where they can be controlled.
- Define clear parameter object shapes.
- Use session APIs matching single-row, list, map, or update semantics.
- Verify binding and mapping against real configuration.

Never allow external clients to pass arbitrary statement IDs for direct execution. Even though an ID is not raw SQL, allowing arbitrary statement selection can bypass the operations and data scopes permitted by a feature.

There is also no need to introduce a generic wrapper layer turning every Mapper method into `execute(String, Map)`; doing so throws away the benefits of typed contracts you already have.

## 12. Isolating Errors When Both Calling Paths Behave Differently

| Symptom | What to Check |
| --- | --- |
| Proxy retrieval fails, string call succeeds | Is the interface registered in the right Mapper registry? |
| Proxy call works, string call reports missing statement | Is the full ID exact, and are both using the same factory? |
| Both report missing statement | Are resources/annotations loaded, and do namespace and ID match? |
| Same ID, parameter property error on one path | Does the parameter object match the names and paths SQL expects? |
| Direct call fails with too many results | Is `selectOne` being used on a multi-row statement? |
| Direct call throws cast exception | What class does the result map actually construct, and is the receiving type right? |
| Optional or map behaves differently from Mapper | Is result wrapping or `selectMap`/map key API missing? |
| Updates are not persisted | Are session/transactions committing per the active management model? |
| Second call shows no SQL in logs | Did local cache or second-level cache serve the result? |
| Batch lacks immediate counts or keys | Has the corresponding execution/flush point occurred yet? |

You can inspect metadata on the factory in use:

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

System.out.println(configuration.hasMapper(CustomerMapper.class));
System.out.println(configuration.hasStatement(
        "example.mybatis.CustomerMapper.search"));
```

For deeper inspection, retrieve the `MappedStatement`, construct `BoundSql` with the exact input, and inspect the generated SQL and parameter mappings. Successfully building `BoundSql` still does not prove the database accepts the SQL or that all real-world data maps cleanly.

Log only necessary diagnostic details. Statement IDs and parameter names are generally helpful; parameter values may contain sensitive data. Do not substitute `?` placeholders with raw value strings and treat that as an exact representation of a `PreparedStatement`.

## 13. Practice Exercises

1. Using the example schema and Mapper, call `findById` via proxy and via full ID. Compare DTO fields, not just row counts.
2. Call `search` using a map containing `filter` and `limit`, then intentionally pass the `CustomerFilter` JavaBean directly. Explain the parameter-shape difference rather than randomly renaming placeholders.
3. Call `selectOne` for a search query returning two customers. Explain why generic receiving types do not alter API cardinality semantics.
4. Create a Mapper XML with a namespace not tied to an interface, load it, and invoke via statement ID. Distinguish statement existence from proxy availability.
5. Register an annotated Mapper and call its statement by ID. Explain why SQL source and calling style are independent choices.
6. Compare both calling styles in the same session when local cache is active, then design a SQL execution check with controlled cache clearing. Point out the limits of `clearCache()`.
7. Perform updates both ways in a test application, committing and rolling back in turn. Verify that persistence behavior is governed by session/transaction management, not proxy presence.

Your work meets expectations when you can identify the actual statement selected, the parameter object seen by SQL, the result-receiving API, and the session/factory managing the call. Those four factors explain most observed differences between Mapper proxies and string statement IDs.