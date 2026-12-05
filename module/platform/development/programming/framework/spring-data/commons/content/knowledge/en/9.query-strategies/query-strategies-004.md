# Scope of `@Query`, Query Languages, and Store-Specific Binding Syntax

In Spring Data, two repositories extending `Repository` or `CrudRepository` do not mean they share a single query language. Many modules provide an annotation with the same simple name `@Query`, yet their query languages, placeholders, and result mapping rules differ.

Within Spring Data Commons, the essential boundary to grasp is between shared abstractions and capabilities provided by each store. A requirement such as "find a tenant's orders by status" can be written in JPQL, SQL, a MongoDB filter, CQL, Cypher, or Elasticsearch Query DSL; each approach has its own constraints.

After this lesson, you should be able to:

- Identify which module a `@Query` belongs to by its full import name.
- Distinguish query languages, placeholders, and result shapes.
- Choose the right value-binding style for a store, especially positional versus named parameters.
- Recognize when a requirement calls for a query-building API or a repository fragment.
- Translate a business requirement to another store while accounting for the data model and query capabilities.

## 1. The Boundary Between Commons and Store Modules

Spring Data Commons provides abstractions such as repositories, query method metadata, `Pageable`, `Sort`, `Page`, and shared supporting mechanisms. The store module connects those abstractions to the storage system.

There is no `org.springframework.data.repository.Query` annotation serving as a universal query language across all stores. The imports below are distinct types:

```java
// JPQL or native SQL in Spring Data JPA
import org.springframework.data.jpa.repository.Query;

// SQL in Spring Data JDBC
import org.springframework.data.jdbc.repository.query.Query;

// SQL in Spring Data R2DBC
import org.springframework.data.r2dbc.repository.Query;

// Document filter in Spring Data MongoDB
import org.springframework.data.mongodb.repository.Query;
```

A Java file only imports the annotation matching the repository being declared; do not paste all of these same-named imports into a single file.

By contrast, the following annotation belongs to the shared module:

```java
import org.springframework.data.repository.query.Param;
```

The existence of `@Param` does not make `:name` valid syntax in every query string. The store must support the corresponding named-binding mechanism.

The path of an invocation can be visualized as follows:

```text
Repository method call
        ↓
Method and parameter metadata
        ↓
Store module's query processor
        ↓
Parse query → bind values → execute
        ↓
Map results to entity/document/projection/return type
```

A method with a valid Java signature can still fail during language parsing, parameter binding, store execution, or result mapping.

## 2. Placing `@Query` Within Query Strategies

| Approach | Meaning | When Appropriate |
|---|---|---|
| Derived query | Module builds the query from the method name | Simple conditions where the method name remains easy to read |
| Declared query | Supply the query via a module-supported mechanism such as `@Query` or named query | Need explicit expression and control over a static query structure |
| Repository fragment / store API | Implement the query yourself using an appropriate template or client | Filters vary widely, structure is dynamic, or specialized capabilities are needed |

The query lookup strategy determines whether the repository searches for a declared query or derives a query from the method name. Names like `CREATE`, `USE_DECLARED_QUERY`, and `CREATE_IF_NOT_FOUND` describe how queries are found or created; specific configuration options belong to the module in use.

A query lookup strategy does not translate JPQL into a MongoDB filter or SQL into Cypher. When choosing a declared query, you still have to write it in a language supported by the store.

Do not add `@Query` merely assuming it is inherently faster than a derived query. Performance depends on the actual query, indexes, data volume, and the storage engine's execution plan.

## 3. Map of Languages and Placeholders by Store

The table below describes typical usage and does not guarantee that every module supports every variant of another.

| Module | `@Query` Annotation | Query Content | Typical Binding |
|---|---|---|---|
| JPA | `org.springframework.data.jpa.repository.Query` | JPQL by default; SQL when native is enabled | `?1`, `?2`; `:tenantId` with `@Param` |
| JDBC | `org.springframework.data.jdbc.repository.query.Query` | Relational database SQL | `:tenantId` with `@Param` |
| R2DBC | `org.springframework.data.r2dbc.repository.Query` | Relational database SQL | `:tenantId`; native bind markers depend on driver |
| MongoDB | `org.springframework.data.mongodb.repository.Query` | JSON-style filter | `?0`, `?1` |
| Cassandra | `org.springframework.data.cassandra.repository.Query` | CQL | `?0`, `?1`; or `:tenantId` with `@Param` |
| Neo4j | `org.springframework.data.neo4j.repository.query.Query` | Cypher | `$tenantId` with `@Param` |
| Elasticsearch | `org.springframework.data.elasticsearch.annotations.Query` | Query DSL JSON query clause | `?0`, `?1` inside the query template |

Two easily confused details:

1. JPQL parameter positions start at `?1`; the MongoDB, Cassandra, and Elasticsearch templates above use `?0` for the first argument.
2. The `$` sign does not mean the same thing everywhere: `$tenantId` is a Cypher parameter, `$gte` is a MongoDB operator, while `$1` can be a PostgreSQL driver bind marker in a SQL context.

For other stores, such as Redis, do not assume you can use SQL, JPQL, or JSON like these examples just because the repository also belongs to Spring Data. Always start from the query mechanisms that module actually provides.

## 4. Understanding Parameter Binding Properly

### 4.1. Value Binding Does Not Replace Query Structure

Binding passes values into parameter slots supported by the module. Values may be strings, numbers, timestamps, collections, or types handled by converters; exact capabilities depend on the store and where the parameter appears.

For example:

```sql
where tenant_id = :tenantId
```

Do not assume the same mechanism can substitute table or column names:

```sql
-- Do not use value binding to choose table names or column names.
select * from :tableName where :columnName = :value
```

In JPQL, `order by :sortProperty` is also not a way to select a sort property by name. Passing the string `"createdAt"` does not turn a parameter into an identifier.

When structural variation is needed, use `Sort` where that query type supports it, a query-building API, or a repository fragment. Field names and sort directions coming from outside must be restricted to a set permitted by the application.

### 4.2. Named Binding and Positional Binding Have Distinct Contracts

With modules supporting named parameters, the mapping can be stated explicitly:

```java
@Param("tenantId") String tenantId
```

If the query uses `:tenantId` while the annotation says `@Param("tenant")`, the names do not match. A Java variable name that happens to match does not fix a mismatched annotation.

Some mechanisms can detect parameter names from compiler metadata, such as when `-parameters` is enabled. Using `@Param` explicitly makes the contract clear and avoids unnecessary reliance on build configuration.

With positional parameters, reordering method arguments can change the binding meaning. Two parameters of the same `String` type are especially easy to swap without the compiler noticing.

### 4.3. Quoting Depends on Context

In JPQL, SQL, and CQL, do not wrap placeholders as string literals:

```sql
-- Incorrect if the goal is to bind a value:
where tenant_id = ':tenantId'
```

This form may compare against the literal string `:tenantId` instead of the parameter.

However, do not apply that rule mechanically to every JSON annotation. Elasticsearch templates typically write string parameters as `"?0"`; MongoDB typically uses `?0` directly in the value position. Understand placeholders inside the exact parser of the module.

### 4.4. Types, `null`, and Collections

- A `String` containing a UUID is not necessarily handled identically to a Java `UUID` argument.
- Enums may be stored as strings, numbers, or custom types depending on mapping.
- Timestamps must match time zone and precision expectations when writing data.
- In SQL/JPQL, `field = :value` does not automatically turn into `field is null` when the argument is `null`.
- MongoDB has its own rules for `null` values and missing fields.
- Collections in `IN` clauses must be supported by the module; empty lists need a clear policy in the application.

Derived query `null`-handling behavior is not a rule that automatically rewrites every `@Query` string.

## 5. Spring Data JPA: JPQL by Default, SQL When Native Is Chosen

The examples in this lesson are self-contained snippets per store. Assume entities/documents, repository scanning, and connections are already configured. Do not reuse a single domain class unchanged across every module while ignoring store-specific mappings.

For JPA, suppose an entity named `PurchaseOrder` has Java properties `id`, `tenantId`, `status`, `createdAt`, and `total`. In this example, `status` has type `String`. The entity maps to the `purchase_order` table, with columns such as `tenant_id` and `created_at`.

### 5.1. JPQL Uses Entities and Properties

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface JpaOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
        order by o.createdAt desc
        """)
    List<PurchaseOrder> findOrders(
        @Param("tenantId") String tenantId,
        @Param("status") String status
    );
}
```

The text blocks in this lesson use Java syntax supporting text blocks; convert to standard strings if your project targets an older Java syntax.

Things to note:

- `PurchaseOrder` is the JPA entity name, which can be customized via `@Entity(name = ...)`.
- `tenantId`, `status`, and `createdAt` are entity properties.
- `:tenantId` and `:status` are parameter names.
- Do not replace `PurchaseOrder` with `purchase_order` while still using JPQL.

A positional-binding version:

```java
@Query("""
    select o from PurchaseOrder o
    where o.tenantId = ?1 and o.status = ?2
    """)
List<PurchaseOrder> findOrdersByPosition(String tenantId, String status);
```

The first argument binds to `?1`. When changing the method parameter order, update the query accordingly. Do not mix named and positional parameters in the same query to try to compensate for one another.

### 5.2. Native SQL Uses Tables and Columns

```java
@Query(value = """
    select po.id
    from purchase_order po
    where po.tenant_id = :tenantId
      and po.status = :status
    """, nativeQuery = true)
List<Long> findOrderIdsNative(
    @Param("tenantId") String tenantId,
    @Param("status") String status
);
```

Here, `purchase_order` and `tenant_id` are database identifiers. Functions, data types, and result-limiting syntax are governed by the database engine. This example selects only a single ID column and assumes it maps to `Long`.

Support for named parameter binding in native queries belongs to the context of Spring Data JPA and the active JPA provider. Do not treat it as guaranteed across every way of calling native SQL on every provider.

If returning an entity, DTO, or projection, the selected columns and aliases must match the mapping mechanism. SQL running cleanly in a database admin tool does not prove the repository can map the results.

### 5.3. Pagination Is an Additional Contract

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

@Query(
    value = """
        select o from PurchaseOrder o
        where o.tenantId = :tenantId and o.status = :status
        """,
    countQuery = """
        select count(o) from PurchaseOrder o
        where o.tenantId = :tenantId and o.status = :status
        """
)
Page<PurchaseOrder> findOrderPage(
    @Param("tenantId") String tenantId,
    @Param("status") String status,
    Pageable pageable
);
```

`Pageable` controls the query, not a business value to bind via `:pageable`. Returning `Page` requires a way to determine the total element count; complex queries demand careful attention to how counting works.

Do not copy `countQuery` from JPA into another store's annotation simply because both are named `@Query`. Complex native queries, groupings, `distinct`, or joins require separate scrutiny for row counts and sort application.

### 5.4. Update Queries Have Separate Requirements

In Spring Data JPA, `update` or `delete` statements declared via `@Query` need the corresponding modifying mechanism, typically `@Modifying`, along with an appropriate transaction boundary. Bulk updates can also leave data in the persistence context out of sync with the database.

Merely adding `@Query("update ...")` to a method returning an entity does not automatically make it a valid update operation. Annotations and execution contracts for modifying queries also belong to each module.

## 6. Spring Data JDBC: `@Query` Contains SQL

Assume the `PurchaseOrder` aggregate has proper mappings to the corresponding table and columns:

```java
import java.util.List;

import org.springframework.data.jdbc.repository.query.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

public interface JdbcOrderRepository
        extends CrudRepository<PurchaseOrder, Long> {

    @Query("""
        select id, tenant_id, status, created_at, total
        from purchase_order
        where tenant_id = :tenantId
          and status = :status
        order by created_at desc
        """)
    List<PurchaseOrder> findOrders(
        @Param("tenantId") String tenantId,
        @Param("status") String status
    );
}
```

This is SQL. Writing `select o from PurchaseOrder o` like the JPA example is out of context here.

When returning an aggregate, the selected columns must satisfy the mapping and constructor used to instantiate the object. If fetching only a few columns, design an appropriate result type or mapping mechanism.

With hand-written SQL, do not assume that adding `Pageable`, `Sort`, or `Limit` to the signature causes the module to automatically rewrite the SQL. Verify the capabilities of the query type and module version in use. If implementing pagination manually, limit syntax and total-count calculation must also fit the database engine.

## 7. Spring Data R2DBC: SQL with Reactive Execution

R2DBC uses SQL inside `@Query`, but belongs to a different module and carries a reactive execution contract:

```java
import org.springframework.data.r2dbc.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

import reactor.core.publisher.Flux;

public interface R2dbcOrderRepository
        extends ReactiveCrudRepository<PurchaseOrder, Long> {

    @Query("""
        select id, tenant_id, status, created_at, total
        from purchase_order
        where tenant_id = :tenantId
          and status = :status
        order by created_at desc
        """)
    Flux<PurchaseOrder> findOrders(
        @Param("tenantId") String tenantId,
        @Param("status") String status
    );
}
```

Two concerns must be separated:

- **Language:** SQL depends on the database engine, table names, column names, and data types.
- **Execution:** `Flux` represents a reactive result stream; that does not turn SQL into a new language.

Named parameters in a repository query may be lowered to the driver's corresponding bind markers. With a PostgreSQL driver you may encounter `$1`, `$2`; other drivers may use different forms. Do not arbitrarily apply `$1` to JPQL or confuse it with Cypher's `$tenantId`.

Changing `List<T>` to `Flux<T>` is also not enough to convert a JDBC repository into R2DBC. You need the right module, connection, mapping, transactions, and reactive processing pipeline.

## 8. Spring Data MongoDB: JSON Describing a Document Filter

Assume `PurchaseOrderDocument` has fields `tenantId`, `status`, and `createdAt`, with `createdAt` appropriately mapped to a timestamp stored in MongoDB:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.mongodb.repository.Query;

public interface MongoOrderRepository
        extends MongoRepository<PurchaseOrderDocument, String> {

    @Query("""
        {
          'tenantId': ?0,
          'status': ?1,
          'createdAt': { '$gte': ?2 }
        }
        """)
    List<PurchaseOrderDocument> findOrders(
        String tenantId,
        String status,
        Instant createdFrom
    );
}
```

In this template:

- `?0` binds `tenantId`, the first argument.
- `?1` binds `status`.
- `?2` binds `createdFrom` via the appropriate conversion mechanism.
- `$gte` is MongoDB's "greater than or equal" operator.
- Properties are resolved according to the module's document mapping; if the stored field name is customized, account for that mapping.

This is a template processed by Spring Data, not a complete JSON document to send verbatim while `?0` or single quotes remain. A plain JSON parser is no substitute for understanding the annotation's syntax.

Out-of-context example:

```java
// Incorrect: JPQL inside a MongoDB annotation.
@Query("select o from PurchaseOrder o where o.tenantId = :tenantId")
```

Adding `@Param("tenantId")` also does not automatically let you write `:tenantId` like SQL. Placeholders in the MongoDB example above are `?0`, `?1`, `?2`.

The `fields` attribute can select returned fields, but it is not JPQL's `select` clause. Returning a partial document must be coordinated with a projection or compatible result type, especially when a constructor requires omitted fields.

If an aggregation pipeline is needed, use the module's supported aggregation mechanism. A `@Query` filter is not a catch-all place for arbitrary MongoDB commands.

## 9. Spring Data Cassandra: CQL Constrained by Key Modeling

CQL looks close to SQL, but read queries also depend on partition keys, clustering keys, and how data is modeled.

Assume a table designed to look up orders by tenant and status:

```sql
CREATE TABLE orders_by_tenant_status (
    tenant_id text,
    status text,
    created_at timestamp,
    order_id uuid,
    total decimal,
    PRIMARY KEY ((tenant_id, status), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

`(tenant_id, status)` is a composite partition key. The query supplies both components and restricts by the clustering column `created_at`:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.data.cassandra.repository.Query;

// Placed in a configured Cassandra repository,
// with the entity and keys properly mapped to the table above.
@Query("""
    select * from orders_by_tenant_status
    where tenant_id = ?0
      and status = ?1
      and created_at >= ?2
    """)
List<OrderByTenantStatus> findRecentOrders(
    String tenantId,
    String status,
    Instant createdFrom
);
```

A named-parameter version:

```java
import org.springframework.data.repository.query.Param;

@Query("""
    select * from orders_by_tenant_status
    where tenant_id = :tenantId
      and status = :status
      and created_at >= :createdFrom
    """)
List<OrderByTenantStatus> findRecentOrdersByName(
    @Param("tenantId") String tenantId,
    @Param("status") String status,
    @Param("createdFrom") Instant createdFrom
);
```

These two methods illustrate the same access pattern; there is no need to keep both in an application without a specific reason.

Proper binding only solves how values are passed. It does not turn a query missing part of the partition key into an efficient option. If you need to fetch all orders for a tenant regardless of status, revisit the table model or query strategy; do not assume adding `ALLOW FILTERING` fixes the design.

## 10. Spring Data Neo4j: Cypher Uses `$name` Parameters

Assume the graph contains nodes labeled `PurchaseOrder`, with properties `tenantId`, `status`, and `createdAt`:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface GraphOrderRepository
        extends Neo4jRepository<PurchaseOrderNode, Long> {

    @Query("""
        MATCH (o:PurchaseOrder)
        WHERE o.tenantId = $tenantId
          AND o.status = $status
        RETURN o
        ORDER BY o.createdAt DESC
        """)
    List<PurchaseOrderNode> findOrders(
        @Param("tenantId") String tenantId,
        @Param("status") String status
    );
}
```

Key distinctions:

- `MATCH`, `WHERE`, and `RETURN` are Cypher clauses.
- `:PurchaseOrder` in the node pattern represents a label, not a SQL named parameter.
- `$tenantId` and `$status` are value parameters.
- `@Param` links method parameter names to Cypher parameter names.

If the domain includes relationships, simply returning `RETURN o` does not mean enough nodes and relationships were fetched to hydrate the entire aggregate. Custom queries must return a result shape matching Spring Data Neo4j's mapping.

Do not treat `$label` or `$relationshipType` as a universal way to substitute graph structure across all Cypher versions. When dynamic labels or relationship types are needed, rely on the capabilities of your running version and supported query-building mechanisms.

## 11. Spring Data Elasticsearch: Query DSL JSON

Assume `PurchaseOrderSearchDocument` maps to an appropriate index where `tenantId` and `status` are `keyword` fields for exact matching:

```java
import java.util.List;

import org.springframework.data.elasticsearch.annotations.Query;
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface SearchOrderRepository
        extends ElasticsearchRepository<PurchaseOrderSearchDocument, String> {

    @Query("""
        {
          "bool": {
            "filter": [
              { "term": { "tenantId": "?0" } },
              { "term": { "status": "?1" } }
            ]
          }
        }
        """)
    List<PurchaseOrderSearchDocument> findOrders(
        String tenantId,
        String status
    );
}
```

Here:

- The string is an Elasticsearch Query DSL JSON query clause.
- `?0` and `?1` reference method arguments in the query template.
- String value placeholders sit inside JSON strings per the module's template syntax.
- `term` is used assuming the fields are mapped as `keyword`.

Do not arbitrarily wrap it in `{"query": ...}` or add full search request properties where a query clause is expected. The structure must match what the module's annotation API expects.

If a field is analyzed `text`, the results of `term` versus a full-text query like `match` can differ dramatically. Successful binding cannot compensate for choosing the wrong query type for the index mapping.

MongoDB JSON and Elasticsearch Query DSL JSON are two different languages. Both using curly braces does not make `{ 'status': ?0 }` and `{ "term": { "status": "?0" } }` interchangeable.

## 12. Query Expressions Are Not a Portable Mechanism

Some modules support expressions inside query strings, potentially involving SpEL or evaluation contexts provided by Spring Data. Support scope, delimiters, available variables, and evaluation timing depend on the module and version.

For example, Spring Data JPA has a mechanism for referencing the entity name inside expression-enabled queries:

```java
@Query("select e from #{#entityName} e where e.tenantId = :tenantId")
List<PurchaseOrder> findForTenant(@Param("tenantId") String tenantId);
```

`#{#entityName}` is resolved in the JPA context, while `:tenantId` remains a value parameter. Do not copy that expression verbatim into JDBC SQL, CQL, or JSON expecting another module to understand the same meaning.

Forms like `#{...}`, `?#{...}`, and `:#{...}` are not three equivalent notations across every store. Whenever an expression is needed, verify:

1. Whether the specific annotation supports that expression form.
2. Whether the expression produces a value or helps construct query structure.
3. Which variables and objects exist in the evaluation context.
4. Whether user input enters as a value parameter or gets concatenated into expression code.

Never accept an arbitrary expression snippet from a request and concatenate it into a query. For many optional conditions, a query-building API or repository fragment is usually easier to express and control than a long expression string.

## 13. Capabilities That Cannot Be Inferred from `@Query` Alone

### 13.1. Pagination and Sorting Are Not Uniform

`Pageable` and `Sort` are shared types, yet how they apply to a declared query belongs to the module. Some cases use offsets, others need cursors or paging state; count queries can be expensive or unsuitable.

When designing an API, determine:

- Whether the caller needs the total element count or only whether a next page exists.
- Which return types the store and query kind support.
- Whether result ordering is deterministic, and whether a tie-breaker key is needed when multiple records share the same sort value.
- By which mechanism filtering, sorting, and result limiting are applied.

Do not project the capabilities of `Page<T>` in JPA queries onto every repository extending Commons abstractions.

### 13.2. Projections Must Match the Result Shape

| Context | What Must Be Checked |
|---|---|
| JPQL | Entity, scalar, interface projection, or matching constructor expression |
| Native SQL / JDBC / R2DBC | Columns, aliases, data types, and object instantiation mechanism |
| MongoDB | Selected fields and projection/constructor requirements |
| Neo4j | Nodes, relationships, and returned record structure |
| Elasticsearch | Document fields and search result mapping |

A query that binds cleanly yet omits data needed by a constructor can still fail during mapping. Conversely, a result type with only a few properties does not by itself prove the store reduced the amount of data read or transferred.

### 13.3. Tenant Isolation and Authorization Are Business Conditions

Parameterization passes values according to the module's mechanism; it does not enforce authorization automatically. In these examples, `tenantId` is placed directly in the condition to express the scope to read.

In a multi-tenant application, a method having an argument named `tenantId` does not prove data is isolated. There must be an actual filter in the query or an intentionally designed isolation mechanism. The source of the tenant value must also match the authenticated context.

If the data query and the count query have different conditions, pagination results can also leak record counts outside the scope the caller is allowed to see.

### 13.4. Binding Does Not Determine Indexes or Query Cost

A query without manual string concatenation can still be slow due to missing indexes, scanning too many partitions, large sorts, or picking the wrong search field. Checking parameter binding and evaluating the data-access model do not replace each other.

With `LIKE`, binding a string does not strip the special meaning of `%` and `_`. If you need to search for literals containing those characters, apply escaping rules appropriate for the language and database engine. Values used as regexes or search expressions also carry the semantics of the operator receiving them.

## 14. Diagnosing Errors Layer by Layer

| Symptom | Diagnostic Question | Example Cause |
|---|---|---|
| Repository fails to build or query fails to parse | Are the import and language right? | SQL inside JPA `@Query` without enabling native mode |
| Parameter cannot be bound | Do names, indices, and argument counts match? | `?0` in JPQL; `:status` with `@Param("state")` |
| Database reports missing table/column | Are you using identifiers for the layer being queried? | `tenantId` instead of `tenant_id` in SQL |
| Query runs but returns no results | Are the type and operator semantics right? | `term` mismatched with index mapping or search intent |
| Failure creating result objects | Are all required columns/fields and aliases present per mapping? | Selecting only ID while returning an aggregate needing more data |
| Cassandra query rejected or unsuitable | Do conditions match partition/clustering keys? | Omitting a partition key component |
| Data from other tenants appears | Is tenant actually enforced in the condition? | Method has a tenant argument, but the query does not use it |
| Incorrect or slow pagination | Are limits, counts, and sorting suitable? | Count query missing filters; expecting automatic SQL rewriting |

Errors can surface at repository creation time or at method execution time, depending on the module and query type. Application startup succeeding does not prove every query and parameter variant is correct.

In real projects, verify cases with matching results, empty results, other tenants' data, values containing quotes, and boundary values actually permitted by the API such as `null` or empty collections. The goal is to verify the contract with the real store and mappings, not just check that a string contains parameter names.

## 15. Practice Exercises

### Exercise 1: Read the Import Before Reading the Query

```java
import org.springframework.data.jpa.repository.Query;

@Query("select * from purchase_order where tenant_id = ?0")
List<PurchaseOrder> findOrders(String tenantId);
```

Point out the wrong assumptions and propose two ways to fix them.

**Solution Hint:** The annotation is in default JPQL mode, yet the string is written in SQL and uses a 0-based index. You can either convert it to JPQL with entity/property names and `?1`; or switch to a native query, use dialect-valid SQL and proper binding, while ensuring the selected columns map cleanly to the result type.

### Exercise 2: Translating a Requirement to MongoDB

Requirement: find a tenant's orders with a specific status, created from a given timestamp onward. Why can't you just change the import from JPA to MongoDB and keep the JPQL string?

**Solution Hint:** Preserve the business intent and input values, but rewrite it as a document filter using `?0`, `?1`, `?2` and `$gte`; revisit timestamp mapping, field names, indexes, and result types. Common repository abstractions do not provide a JPQL-to-MongoDB translator.

### Exercise 3: Choosing Sort Structure

An API receives `sortField` from a request. A developer writes `order by :sortField` and binds the string `"createdAt"`. Does this select the sort property?

**Solution Hint:** That is a value parameter, not a way to select an identifier. Whitelist allowed sort fields, then apply them through supported `Sort` or an appropriate query-building API/fragment. Separately verify whether sorting is supported for the query type in use.

### Exercise 4: Cassandra Valid Binding but Unsuitable Query

Given the `orders_by_tenant_status` table above, a method only filters `tenant_id = ?0` and `created_at >= ?1`. Would switching to named parameters solve the issue?

**Solution Hint:** The query is missing `status`, a component of the composite partition key. Changing placeholder syntax does not fix the access pattern. Revisit the table serving this use case or choose a design suited to Cassandra's model.

## 16. Key Takeaways

- The full import determines which store `@Query` belongs to; Commons does not provide one universal `@Query` language.
- JPQL uses entities and properties; SQL uses tables and columns; other stores have their own query languages.
- Placeholders are not portable: distinguish `?1`, `?0`, `:name`, `$name`, and driver bind markers.
- Value binding does not substitute table names, column names, labels, or query structure under a single universal rule.
- Pagination, count queries, projections, modifying queries, and expressions must all be evaluated per module and query kind.
- When moving across stores, redesign the query around the target data model and store capabilities, then verify execution and result mapping.
