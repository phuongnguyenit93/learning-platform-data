# Avoiding Mistaking MyBatis-Plus or External Utilities for Core Capabilities

A project may use MyBatis alongside Spring Boot, MyBatis-Plus, PageHelper, MyBatis Generator, and various internal utilities. Because all of these components appear along the data-access path, readers can easily assume every API is a built-in capability of core MyBatis.

This confusion directly harms code organization: a module described as plain MyBatis ends up requiring `BaseMapper`, an API DTO becomes coupled to a plugin's pagination type, or a handwritten SQL statement is assumed to automatically include a soft-delete predicate. To stay in control of SQL and mapping, you must know which component provides each feature, what configuration it needs, and what scope it affects.

## 1. MyBatis is the core; the ecosystem supplies other roles

Core MyBatis provides concepts such as:

- `SqlSessionFactory`, `SqlSession`, executors, and mapped statements.
- Mapper interfaces bound to XML or annotation SQL.
- Parameter binding via `#{...}`, named parameters, and related rules.
- XML dynamic SQL tags such as `<if>`, `<foreach>`, `<where>`, `<set>`, and `<choose>`.
- `resultMap`, associations, collections, and result mapping.
- `TypeHandler`, plugin `Interceptor`, and `LanguageDriver`.
- Local cache and second-level cache per MyBatis configuration.
- Transactions via the configured transaction mechanism and corresponding session operations.

Those capabilities do not mean core MyBatis comes with a generic CRUD base class for every entity, writes dialect-specific pagination SQL automatically, injects tenant filters, configures Spring transactions, or generates Java models from tables.

Additional features can come from external libraries or handwritten code. The fact that a feature sits outside core does not make it less valuable; what matters is identifying its exact dependency and contract.

## 2. Map of commonly seen components

| Component | Primary role | Identification examples |
|---|---|---|
| Core MyBatis | SQL execution and mapping | `org.apache.ibatis.session.SqlSession`, `org.apache.ibatis.annotations.Select` |
| MyBatis-Spring | Integrates MyBatis with Spring | `SqlSessionTemplate`, `@MapperScan`, joins Spring transactions per config |
| MyBatis Spring Boot starter | Configuration support in Spring Boot | Auto-configuration and `mybatis.*` properties for the integrated version |
| MyBatis-Plus | Extends MyBatis with CRUD, wrappers, and utilities | `BaseMapper`, `LambdaQueryWrapper`, `com.baomidou...` annotations |
| PageHelper | Pagination mechanism via integration/plugin | `com.github.pagehelper.PageHelper` |
| MyBatis Generator | Generates code from database metadata | Models, Mappers, XML, or outputs per target runtime |
| MyBatis Dynamic SQL | Separate library for building SQL via Java DSL | APIs in `org.mybatis.dynamic.sql` |
| Project utilities | Team-built conventions and behaviors | `TenantContext`, `BaseRepository`, internal wrappers or interceptors |

MyBatis Generator and MyBatis Dynamic SQL belong to the MyBatis ecosystem yet remain separate components that must be explicitly chosen and configured. "Same ecosystem" does not mean those APIs are available when only the core dependency is declared.

Core MyBatis also includes Java SQL-building helpers such as `org.apache.ibatis.jdbc.SQL` alongside SQL providers. Do not call every form of Java-based SQL construction "MyBatis Dynamic SQL"; verify the exact API in use.

## 3. Check imports before concluding what features exist

Example plain mapper:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface OrderMapper {
    @Select("SELECT id FROM orders WHERE status = #{status}")
    java.util.List<Long> findIdsByStatus(@Param("status") String status);
}
```

The method's SQL is declared explicitly. MyBatis knows which statement corresponds to that call.

Another example:

```java
import com.baomidou.mybatisplus.core.mapper.BaseMapper;

public interface OrderPlusMapper extends BaseMapper<OrderEntity> {
}
```

Here `BaseMapper` is a MyBatis-Plus API. This generic interface is not a core MyBatis CRUD class that any mapper can extend simply by adding `org.mybatis:mybatis`.

Even when a project compiles because a transitive dependency supplies the class, proper runtime configuration is still required for extended statements to work. Adding an import does not configure the entire integration mechanism.

### Imports are clues; resolved artifacts are stronger proof

| Import or API | Source to inspect |
|---|---|
| `org.apache.ibatis.annotations.Mapper` | Core MyBatis |
| `org.mybatis.spring.annotation.MapperScan` | MyBatis-Spring |
| `org.springframework.transaction.annotation.Transactional` | Spring transactions |
| `com.baomidou.mybatisplus.core.mapper.BaseMapper` | MyBatis-Plus |
| `com.baomidou.mybatisplus.annotation.TableName` | MyBatis-Plus |
| `com.github.pagehelper.PageHelper` | PageHelper |
| `org.mybatis.dynamic.sql...` | MyBatis Dynamic SQL |

Package names offer a quick lookup, yet to confirm actual dependencies you must inspect resolved artifacts and their versions. A class pulled in via a starter or transitive dependency still has its own owning library.

## 4. MyBatis-Plus CRUD examples must be named accurately

Illustrative entity:

```java
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;

@TableName("orders")
public class OrderEntity {
    @TableId
    private Long id;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Mapper:

```java
import com.baomidou.mybatisplus.core.mapper.BaseMapper;

public interface OrderPlusMapper extends BaseMapper<OrderEntity> {
}
```

Building predicates with a wrapper:

```java
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;

LambdaQueryWrapper<OrderEntity> condition =
    new LambdaQueryWrapper<OrderEntity>()
        .eq(OrderEntity::getStatus, "OPEN");

java.util.List<OrderEntity> rows = mapper.selectList(condition);
```

This is MyBatis-Plus usage. Generic CRUD, entity metadata, and wrappers belong to that extension layer. They are not built-in alternatives inside core MyBatis XML mappers.

The example illustrates only a status condition and does not represent every business constraint in a multi-tenant system. Projects must still define tenant filters, access rights, soft deletes, and query limits per actual contracts.

If moving this code to a module containing only core MyBatis, replace wrappers and generic CRUD with SQL or another SQL-building mechanism used by that module. You cannot simply swap dependency names while keeping all the same APIs.

## 5. Pagination: RowBounds, handwritten SQL, and plugins are three distinct options

### RowBounds is a core concept

`RowBounds` exists in MyBatis, yet you should not assume it converts every `SELECT` into dialect-appropriate physical pagination SQL. Limiting at the MyBatis/JDBC layer and driver capabilities can behave differently from SQL with explicit `LIMIT/OFFSET` or equivalent syntax.

A plugin can intercept calls to generate physical pagination, but that is behavior of the plugin and active configuration—not a universal guarantee merely because a method accepts `RowBounds`.

### Pagination SQL can be written in plain MyBatis

PostgreSQL example:

```java
public interface OrderSearchMapper {
    java.util.List<OrderRow> search(
        @org.apache.ibatis.annotations.Param("status") String status,
        @org.apache.ibatis.annotations.Param("limit") int limit,
        @org.apache.ibatis.annotations.Param("offset") long offset
    );
}
```

```xml
<mapper namespace="com.example.OrderSearchMapper">
  <resultMap id="orderRow" type="com.example.OrderRow">
    <id property="id" column="id"/>
    <result property="status" column="status"/>
  </resultMap>

  <select id="search" resultMap="orderRow">
    SELECT id, status
    FROM orders
    <where>
      <if test="status != null">
        status = #{status}
      </if>
    </where>
    ORDER BY id DESC
    LIMIT #{limit} OFFSET #{offset}
  </select>
</mapper>
```

The interface in this example belongs to package `com.example`; DTO `OrderRow` holds matching properties. `limit` and `offset` must be validated before calling.

Here physical SQL is written directly by the developer. There is no page object automatically knowing the total record count; if the use case needs a total, add a count query or another suitable design.

### PageHelper and MyBatis-Plus pagination are extensions

If you see `PageHelper.startPage(...)`, inspect the PageHelper dependency and configuration. If you see `Page`, `IPage`, or a MyBatis-Plus pagination interceptor, identify the exact MyBatis-Plus classes and setup.

Never install multiple pagination mechanisms simultaneously on the same query path without verifying order and scope. Having a plugin inject pagination onto SQL that already includes pagination can cause unintended SQL rewrites.

## 6. Features frequently misattributed to core MyBatis

| Claimed feature | What to verify before relying on it |
|---|---|
| "Mappers have built-in insert/update/delete for entities" | Which generic mapper supplies them, and how metadata is configured |
| "Automatically adds tenant predicates" | Which plugin or SQL does it; which paths are covered |
| "Automatic soft delete" | Which utility's annotations/config apply; does custom handwritten SQL get it? |
| "Automatic optimistic locking via version" | Which mechanism adds version checks and increments; which methods are supported |
| "Auto-populates createdAt, updatedAt" | Java-side fill handler, database default, trigger, or application code |
| "Auto-generates IDs" | JDBC generated keys, `selectKey`, database sequences, or app ID generator |
| "Auto-creates schema from entities" | Which tool executes DDL; MyBatis mappings are not migrations |
| "Built-in Redis caching" | Which cache adapter and configuration; core does not choose Redis on its own |
| "Transactions come from BaseMapper" | What actual transaction manager and service boundaries are configured |

Do not ask only "do we have this feature?" Also ask "where does this feature apply, and when does it not apply?"

## 7. Extension annotations do not guarantee every handwritten SQL statement is rewritten

### Soft delete

A MyBatis-Plus soft-delete annotation or configuration can affect operations managed by that mechanism. Never assume any arbitrary handwritten XML statement will automatically receive:

```sql
AND deleted = 0
```

Depending on the operation type and integration setup, custom SQL may need to write that predicate explicitly. Contracts must be verified using the final SQL and returned results.

### Optimistic locking

Having a version field does not prevent lost updates by itself. You need a mechanism that actually appends the expected-version condition, increments the version, and interprets results. Plugins may support only specific method shapes, parameters, or statement types depending on version.

If custom SQL falls outside supported scope, write and test that predicate explicitly. Never assume from an annotation name alone that every `UPDATE` is safe under concurrency.

### Automatic field filling

A Java-side timestamp fill handler differs from a database `DEFAULT` or trigger. It may not execute for another write path, a specialized SQL statement, or an external application.

Know which source is canonical for each value and which writers honor that convention.

### Tenant scoping and caching

A tenant-injecting plugin is not proven cache-safe simply because the SQL on a cache miss includes the tenant predicate. Verify transformation timing, parameters, and cache keys. Actors using raw SQL or other datasources may also sit outside plugin scope.

These issues belong to extension contracts and project usage; calling everything "MyBatis" does not solve them.

## 8. Spring integration is a distinct boundary

A method annotated with `@Transactional` uses Spring's configured transaction management. MyBatis-Spring enables sessions and MyBatis operations to participate properly in that environment.

Distinguish:

```text
Core MyBatis:
    provides sessions, executors, and configured transaction mechanisms.

MyBatis-Spring:
    integrates mappers/sessions with Spring and Spring transactions.

Spring Boot starter:
    provides integration configuration support in Spring Boot apps.

MyBatis-Plus:
    adds data-access capabilities and utilities per configuration.
```

Extending `BaseMapper` does not establish a use-case transaction spanning multiple operations. Commit/rollback boundaries still belong in services with an appropriate transaction manager.

With multiple `SqlSessionFactory` instances, mappers and plugins must attach to the right factory. Seeing an interceptor class in the dependency tree does not prove it is registered on the factory used by a given use case.

## 9. Organize code so extension dependencies stay cleanly scoped

If the business domain does not need to know about MyBatis-Plus or PageHelper, keep them inside the persistence adapter:

```text
order/
├── domain/
│   ├── Order.java
│   └── OrderRepository.java
├── application/
│   └── OrderService.java
└── persistence/
    └── mybatisplus/
        ├── OrderEntity.java
        ├── OrderPlusMapper.java
        └── MyBatisPlusOrderRepository.java
```

If using only core MyBatis, the package can be `persistence/mybatis`. Package names are not technical requirements; they help readers spot the chosen implementation and dependencies.

Do not create both implementations if the project uses only one option. Separating an adapter is helpful when it protects a real contract; do not wrap every method just to add class names.

### Keep utility page types from leaking unintentionally

If a public API or domain contract returns `IPage` or a plugin page type directly, callers become coupled to that library. That may be fine in an internal app, provided it is an intentional decision.

A dedicated contract can hold only what is needed:

```java
public record PageResult<T>(
    java.util.List<T> items,
    long total,
    int page,
    int size
) {
}
```

The adapter maps utility outputs to this contract. The example requires Java 17; older Java projects can use a standard class.

Include `total` only when the use case truly needs it and calculates it accurately. A "has next page" contract can fit better when you want to avoid count queries.

## 10. How to inspect a project to identify real capabilities

### Step 1: check resolved dependencies

Inspect build files and the dependency tree to see:

- Which version of `org.mybatis:mybatis` is present.
- Which MyBatis-Spring or Spring Boot starter is included.
- Whether MyBatis-Plus, PageHelper, or another generic mapper exists.
- Whether transitive dependencies or version overrides apply.

Do not guess from repository names or outdated READMEs. A starter can pull in additional components, and the resolved runtime classpath governs which classes actually load.

### Step 2: check imports and extended types

Look for `BaseMapper`, wrappers, page types, entity annotations, and configuration classes. For a class named `BaseRepository`, open its project definition: that name alone does not prove it belongs to MyBatis or any external library.

### Step 3: check runtime configuration

Identify which factory manages which mappers, which interceptors are registered, their order, driver settings, and cache settings. A dependency present on the classpath yet unwired at runtime has no effect.

### Step 4: check final SQL and runtime behavior

Use a test environment to observe final SQL, bind values, and results. Test key paths such as generic CRUD, custom XML, batching, cache hits, and transactions.

SQL logs illuminate a single execution, yet do not prove other call paths behave identically. In particular, cache hits may send no new SQL to JDBC at all.

### Step 5: document feature sources and conditions

A useful summary reads like:

```text
Physical pagination for the order search screen:
- Provided by mechanism X.
- Attached to SqlSessionFactory Y.
- Applies to mapper group Z.
- Custom SQL of kind W requires separate handling.
```

This is far more informative than "MyBatis has automatic pagination."

## 11. When using external documentation or examples

Before copying a snippet, check:

1. Which library and target runtime the example uses.
2. Full imports for types such as `Mapper`, `Page`, and `QueryWrapper`.
3. Which configurations the author omitted assuming they already exist.
4. Whether library versions are compatible with your project's environment.
5. Whether the example uses internal plugins or custom base classes.
6. Whether behavior has caveats for custom SQL, database dialects, or specific methods.

Never mix arbitrary starters and override core versions randomly just to resolve a missing class. Select a coherent integration stack first and check what the starter already supplies.

When upgrading, verify against the APIs and contracts of the target version. Identical feature names do not guarantee identical dependencies, methods, or configuration behavior across versions.

## 12. Test right at extension boundaries

| Application claim | What should be verified |
|---|---|
| All business queries are tenant-scoped | Covered mapper groups, custom SQL, caches, and related read/write paths |
| Soft deletes never expose deleted records | Both generic CRUD and actual handwritten queries |
| Optimistic locking protects updates | Concurrent competing updates and final persisted state |
| Pagination returns accurate data | Physical SQL, deterministic ordering, page/count consistency, and dialect |
| Timestamps auto-fill on required writes | Every supported write path, including nulls and custom methods |
| Use case rolls back atomically | Invoke through real transaction configuration and inspect data after errors |

You do not need to rewrite tests for an entire third-party library. You need to prove your integration and the assumptions your business logic depends on.

A test that only mocks `BaseMapper` does not prove a tenant interceptor ran. A test that only checks a `@TableLogic` annotation does not prove custom XML excludes soft-deleted rows. Behavior must be verified where SQL and real configuration meet.

## 13. Guidelines for naming capabilities in code and docs

Phrase statements precisely:

- "This mapper uses MyBatis-Plus `BaseMapper` for basic CRUD."
- "This query implements PostgreSQL pagination directly in XML."
- "PageHelper provides pagination for the configured mapper group."
- "Spring manages use-case transactions via MyBatis-Spring."
- "MyBatis Generator generates models and mappers from the reference schema."

Such descriptions pinpoint sources, preconditions, and ownership. They tell maintainers which config to inspect, where to test, and what changes when removing or upgrading a dependency.

Core MyBatis provides a flexible SQL and mapping foundation. Extensions can make work more convenient, yet they must be recognized as dependencies with distinct contracts and scopes. Organizing code along those boundaries lets projects use utilities intentionally while always understanding which SQL executes and which mechanism guarantees desired behavior.