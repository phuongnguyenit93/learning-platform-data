# Reading Query, Type System, and SQL Generation Changes Before Upgrading

Upgrading Hibernate is not just swapping a dependency and restarting the application. A change in the HQL parser, semantic query model, Java/JDBC type system, or SQL generation can cause an old query to be rejected, return a different data type, generate different `JOIN`s, or execute with a different query plan. Source code can stay nearly unchanged while production behavior shifts.

For example, a long-standing reporting query relied on implicit type conversion in an older Hibernate version. After upgrading, Hibernate checks expression types more strictly and rejects incompatible comparisons. A native query still runs, yet an enum binds with a different JDBC type. A query fetching a collection alongside pagination still returns results, yet reads far more rows and becomes noticeably slower.

Before upgrading, read the migration guide and release notes for the exact target version, then verify three layers:

1. **Query language and semantics:** Are HQL/JPQL/Criteria parsed, type-checked, and interpreted correctly?
2. **Type system and parameter/result mapping:** Are Java types, Hibernate types, and JDBC types still compatible with mappings, functions, and the driver?
3. **SQL generation:** Does the new SQL match the database, schema, indexes, constraints, locking, and performance expectations?

This lesson belongs to the **Upgrade and Compatibility** chapter of the *Data Persistence Relational Access ORM Hibernate* module. Examples focus on migrating Hibernate ORM 5.x to 6.x because that is a major transition, though the process of reading changes applies to every upgrade. Exact API details must be verified against your actual minor version; do not generalize 6.0 notes to all 6.x or later releases.

## 1. Why Must You Read Changes Before Changing Dependencies?

A query passes through multiple layers:

~~~mermaid
flowchart TD
    A["Application query code"] --> B["HQL / JPQL / Criteria parser"]
    B --> C["Semantic query model and type checking"]
    C --> D["SQL AST and SQL generation"]
    D --> E["Dialect and JDBC type mapping"]
    E --> F["Database execution"]
    F --> G["Result extraction and Java values"]
~~~

A successful query must be compatible across the entire pipeline. Failure signals by layer:

| Layer | Post-upgrade symptom | Risk example |
| --- | --- | --- |
| Query grammar | Parse error | Old extension syntax no longer accepted |
| Semantic/type checking | Query validation error | Two expressions have incompatible types |
| Result typing | Cast/DTO construction error | Result type differs from expectation |
| Parameter binding | JDBC binding error or wrong result | Enum, UUID, temporal, null parameter |
| SQL generation | SQL syntax/column error | Dialect or identifier quoting changed |
| Query plan | Runs slowly despite right results | Join, cast, or parameter type affects index |
| Result extraction | Wrong precision/temporal value | JDBC type and Java mapping differ |

An upgrade may cause an old query to fail earlier. Sometimes that is beneficial because the query was previously ambiguous or relied on non-portable conversions. Identify these upfront to fix them intentionally.

### 1.1. Do Not Read Only the Removed API List

Behavioral changes can reside in:

- HQL parser and grammar.
- Type inference and semantic validation.
- Implicit joins and path navigation.
- Function registration/return types.
- Parameter type inference.
- Java-to-JDBC type mapping.
- Dialect defaults and SQL rendering.
- Multi-table `UPDATE`/`DELETE` strategies.
- Fetching, pagination, and query cache behavior.
- SQL logging and diagnostics.

Read release notes for behavioral changes, not only compile errors.

## 2. Read Upgrade Documentation for the Exact Version

Before editing code, record the exact stack:

~~~text
Current Hibernate: 5.x.y.Final
Target Hibernate: 6.x.y.Final
Jakarta Persistence API: target-supported version
Database: DBMS and major version
JDBC driver: artifact and version
JDK: compile/runtime version
Framework: Spring Boot/Spring Framework version
~~~

Do not take an example from one minor release and assume every version behaves the same.

### 2.1. Order of Documentation to Read

1. Migration guide from the current major version to the target major version.
2. Release notes for each relevant minor version.
3. User Guide of the exact target version, especially Query Language, Basic Types, Custom Types, Dialects, and fetching.
4. The Jakarta Persistence specification implemented by the target.
5. Javadocs for the APIs in use and their replacements.
6. Release notes of Spring Boot/framework BOM, JDBC driver, and DBMS.
7. Specific issues/release notes if the application uses extensions or internal APIs.

### 2.2. Build a Query Inventory

Collect queries from:

- HQL/JPQL in repositories and services.
- Criteria API and Specifications.
- Named queries on entities/XML.
- Native SQL and stored procedure calls.
- Dynamic query builders.
- Report/analytics queries.
- Bulk `UPDATE`/`DELETE`.
- Queries generated by frameworks or third-party libraries.
- Custom functions, custom types, and custom `Dialect`.
- Queries that run only in scheduled jobs or production features.

For each query, record source, purpose, expected result type, DBMS, frequency, data size, and criticality.

### 2.3. Prioritize High-Risk Areas

| Priority | Query shape | Why it needs attention |
| --- | --- | --- |
| High | Native SQL, stored procedures, custom `Dialect` | Depends on DBMS and JDBC mapping |
| High | HQL with implicit joins, functions, complex subqueries | Parser/type inference/SQL AST may change |
| High | Bulk mutations and versioned entities | Mutation strategy and lifecycle differ |
| High | Fetch joins + pagination | Can multiply rows or alter pagination behavior |
| High | Enum, UUID, JSON, custom `UserType` | Java/JDBC type mapping |
| Medium | DTO constructor projections | Constructor/type compatibility |
| Medium | Aggregates, `CASE`, `COALESCE` | Return type inference |
| Medium | Named/positional parameters | Type inference and binding |
| Medium | Simple entity lookup | Lower query-language complexity |

Lower priority does not mean ignore; it helps order the review.

## 3. HQL and the Semantic Query Model

HQL is Hibernate's query language, close to JPQL but with its own extensions. In Hibernate 6, the query engine was significantly reorganized: queries are parsed and built into a semantic representation before translating into an SQL AST and Dialect-specific SQL.

Consequently, a query previously accepted due to lenient interpretation may now be checked more strictly.

### 3.1. Valid Syntax Does Not Guarantee Valid Semantics

~~~java
List<Order> rows = session.createQuery(
        "from Order o where o.totalAmount = :value",
        Order.class
    )
    .setParameter("value", value)
    .getResultList();
~~~

If `totalAmount` is `BigDecimal`, bind a matching `BigDecimal`. Do not pass a `String` and rely on implicit conversion by the database or legacy Hibernate.

A query can parse yet fail semantic validation due to:

- Comparing incompatible expressions.
- Unregistered function or incompatible return type.
- Non-existent or invalid path.
- Constructor projection mismatching argument types.
- Combining enum, numeric, temporal, or entity expressions with unclear semantics.

### 3.2. Path Navigation and Implicit Joins

~~~java
select o
from PurchaseOrder o
where o.customer.address.city = :city
~~~

Path navigation across associations causes Hibernate to generate implicit joins. After upgrading, SQL aliases, join order/type, or how the query is optimized may differ even though the HQL is unchanged.

When it clarifies semantics, write an explicit `JOIN`:

~~~java
select o
from PurchaseOrder o
join o.customer c
join c.address a
where a.city = :city
~~~

Do not add `JOIN`s solely to force SQL to look identical to the old version; the goal is correct semantics and an appropriate plan.

### 3.3. Optional Associations

If an association is optional, path navigation can change the set of root rows depending on expression/join semantics. Determine whether root entities must be preserved when the association is null. If so, write `LEFT JOIN` and place the predicate appropriately:

~~~java
select o
from PurchaseOrder o
left join o.customer c
where c is null or c.status = :status
~~~

Test the case where the association does not exist; do not use fixtures that always have complete related rows.

### 3.4. JPQL Compliance and Hibernate Extensions

HQL offers capabilities beyond JPQL. If the application enables JPQL compliance or uses Hibernate extensions, verify target behavior under the actual configuration.

CTEs, window functions, derived roots, lateral joins, or special function syntax depend on version and `Dialect`. Do not use the latest docs to assume an older version supports the same syntax.

## 4. Checking Query Result Types

The result type is the contract between the query, Java code, and returned API. A query can run yet return a different type, causing cast, DTO construction, or serialization errors.

### 4.1. Single Selection and Typed Queries

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
        "select o from PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();
~~~

Scalar selection:

~~~java
List<BigDecimal> totals = entityManager.createQuery(
        "select o.totalAmount from PurchaseOrder o",
        BigDecimal.class
    )
    .getResultList();
~~~

Declaring the appropriate result class helps the compiler/provider validate clearly. Avoid declaring overly broad types and casting in many places.

### 4.2. Multiple Selections

When a query selects multiple expressions, define the result shape clearly:

~~~java
List<Object[]> rows = entityManager.createQuery(
        "select o.id, o.status from PurchaseOrder o",
        Object[].class
    )
    .getResultList();
~~~

Or use a DTO constructor expression:

~~~java
public record OrderSummary(
        Long id,
        OrderStatus status,
        BigDecimal totalAmount
) {}
~~~

~~~java
List<OrderSummary> summaries = entityManager.createQuery(
        """
        select new com.example.reporting.OrderSummary(
            o.id, o.status, o.totalAmount
        )
        from PurchaseOrder o
        """,
        OrderSummary.class
    )
    .getResultList();
~~~

The constructor must have the right parameter order and compatible types. Check wrappers/primitives, numeric widening, enums, and nullability.

### 4.3. Tuple Projection

If you want to access fields by alias rather than index:

~~~java
List<Tuple> rows = entityManager.createQuery(
        """
        select o.id as orderId,
               o.status as orderStatus
        from PurchaseOrder o
        """,
        Tuple.class
    )
    .getResultList();

for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    OrderStatus status =
            row.get("orderStatus", OrderStatus.class);
}
~~~

Aliases are part of the result contract. Test aliases if code reads by name.

### 4.4. Aggregate Return Types

Aggregates have specific typing rules. `COUNT` typically returns `Long`; `SUM` depends on the numeric expression type per query-language rules. Do not assume the result always matches the input field type.

~~~java
Long count = entityManager.createQuery(
        "select count(o) from PurchaseOrder o",
        Long.class
    )
    .getSingleResult();
~~~

~~~java
BigDecimal total = entityManager.createQuery(
        "select sum(o.totalAmount) from PurchaseOrder o",
        BigDecimal.class
    )
    .getSingleResult();
~~~

Check empty results: `SUM`/`AVG` can return `NULL` whereas `COUNT` returns `0`. DTOs and primitive mappings must handle this properly.

### 4.5. CASE, COALESCE, and NULL

~~~java
select coalesce(o.discountAmount, 0)
from PurchaseOrder o
~~~

Integer literals have their own type. When an expression mixes `BigDecimal`, integer, long, or DB-specific functions, type inference must be checked. Use literals/parameters matching the domain type when needed.

Do not convert `NULL` to zero if business logic distinguishes "no data" from "value zero".

## 5. Parameter Binding and Type Inference

Parameters are where the Hibernate type system meets JDBC binding.

### 5.1. Named Parameters

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
        """
        select o from PurchaseOrder o
        where o.createdAt >= :from
          and o.createdAt < :to
        """,
        PurchaseOrder.class
    )
    .setParameter("from", fromInstant)
    .setParameter("to", toInstant)
    .getResultList();
~~~

The parameter's Java type must match the mapped attribute. For temporal values, clarify `Instant`, `LocalDate`, `LocalDateTime`, timezone semantics, and the database column type.

### 5.2. Null Parameters Can Be Ambiguous

~~~java
query.setParameter("status", null);
~~~

`null` carries no runtime Java type. The provider may infer the type from the query expression; in native SQL or complex queries, inference may lack sufficient information.

If a query needs a null parameter, declare the type using the appropriate Hibernate/JPA version API or write an explicit predicate:

~~~java
where (:status is null or o.status = :status)
~~~

This pattern still needs type-inference and query-plan checking; do not apply it mechanically if the DB planner does not optimize it well.

### 5.3. Positional Parameters

JPQL uses ordinal parameters like `?1`, `?2` per the specification. Native SQL and Hibernate APIs have their own binding rules depending on the query/API type. Do not batch-replace question marks with ordinal syntax without verifying whether a query is JPQL, HQL, or native SQL.

Named parameters are usually easier to review and less prone to ordering mistakes in long queries.

### 5.4. Enum Parameters

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

Bind the Java enum value:

~~~java
query.setParameter("status", OrderStatus.PAID);
~~~

Do not bind a `String` relying on DB casts if the expression is defined as an enum. Changing `STRING` to `ORDINAL` is a schema/data contract change, not a simple query optimization.

## 6. Function Registry and Return Types

HQL can call database functions and functions registered by Hibernate. For a function, determine:

- Name and syntax.
- Argument count/types.
- Return type.
- SQL rendering per `Dialect`.
- Null semantics if it affects the expression.

Example:

~~~java
select lower(c.email)
from Customer c
where lower(c.email) = :email
~~~

If the application has custom functions, check the registration API in the target version. Function registry extension APIs change across major releases; do not carry over old custom code without reading the migration guide.

### 6.1. Check Return Types

Does the function return string, numeric, boolean, or temporal? If Hibernate does not know the return type, query composition or DTO projection may fail semantic checking or JDBC extraction.

For custom functions, declare the return type explicitly via the target API and integration-test on each `Dialect`.

### 6.2. Function Portability

A function with the same name in two DBMSs is not guaranteed to have identical semantics. Collation, timezone, string length, rounding, and `NULL` behavior may differ. Applications supporting multiple DBMSs must test each `Dialect` or provide separate implementations.

## 7. Hibernate Type System: Java Type, Hibernate Type, and JDBC Type

A value passes through multiple layers:

~~~mermaid
flowchart LR
    A["Java attribute type"] --> B["Hibernate Java/type mapping"]
    B --> C["JDBC type and binder/extractor"]
    C --> D["Database column type"]
    D --> E["JDBC result extraction"]
    E --> F["Java value"]
~~~

Do not treat a Java type and a database column type as the same concept.

For example, a `UUID` in Java can be stored as native UUID, binary, or character depending on the DBMS/configuration. A `Boolean` can map to `BOOLEAN`, `BIT`, numeric, or another representation. `Instant` and `LocalDateTime` have different timezone semantics. A change in Hibernate's type system or `Dialect` can alter SQL binding/extraction.

### 7.1. JavaType and JdbcType

Hibernate 6 organizes the type system into parts with clearer responsibilities, including Java-side representation and JDBC-side SQL types/binding. When upgrading custom type code, read the migration guide on:

- `BasicType` and type registries.
- `JavaType` descriptors.
- `JdbcType` descriptors.
- Value binders/extractors.
- Mutability plans.
- Type contributors.
- `UserType` API.
- SQL type codes and `Dialect` support.

Do not just fix imports so the code compiles. Verify that data binds/extracts properly against the schema and driver.

### 7.2. Custom UserType

If the application has a custom `UserType` or type contributor, inspect API signatures and semantics in the target version. Legacy type APIs may have been altered or split in responsibility. A custom type that compiles yet has a wrong binder/extractor can still persist corrupted data.

Test custom types with:
- Persist then reload.
- Query parameter binding.
- Criteria predicates.
- Null values.
- Dirty checking/mutability.
- Cache serialization if enabled.
- Actual schema type.
- Round-trip through the production JDBC driver.

### 7.3. @JdbcTypeCode and @JavaType

Hibernate provides mapping APIs/annotations to specify JDBC/Java types when necessary. Before using them, check the API of your target version and verify whether the default mapping already suffices.

Do not add type overrides solely to make a query compile without understanding the database column and existing data.

## 8. Data Types Requiring Special Inspection

### 8.1. UUID

Verify whether UUIDs are stored as native, binary, or text. Check DDL, JDBC binding type, native query parameter type, index/equality comparisons, migration/backfill, and interoperability with other applications.

Do not change UUID storage representation in the same ORM upgrade without a migration/data compatibility plan.

### 8.2. Enum

With `EnumType.STRING`, the column typically stores enum names; with `ORDINAL`, the column stores ordinal numbers. If enum order changes, old ordinal data may be interpreted as different values. Test query parameters and schema values, not only Java serialization.

### 8.3. BigDecimal and Numeric Precision

Check precision/scale in DDL, JDBC extraction, aggregate result types, and rounding. Do not use `double` in tests for monetary values.

### 8.4. Temporal Values

Distinguish `LocalDate`, `LocalDateTime`, `Instant`, and `OffsetDateTime`. Check JVM timezone, JDBC driver, database session, and column type. Range queries can shift results if timezone conversion or precision differs.

### 8.5. JSON, Arrays, and Vendor-Specific Types

JSON/JSONB, arrays, spatial types, and custom DB types depend on `Dialect`/driver. Check DDL, binding, extraction, query operators, and index usage. Do not assume HQL functions/Criteria expressions are portable.

## 9. SQL Generation and Dialect

Hibernate translates query semantics into SQL matching the `Dialect`, mappings, table/column metadata, and database capabilities. SQL can change in:

- Aliases and alias numbering.
- Join order/type.
- Subquery rendering.
- Parameter marker positions.
- Identifier quoting.
- Pagination syntax.
- Lock clauses.
- Casts and JDBC types.
- Sequence/identity retrieval.
- Multi-table `UPDATE`/`DELETE` strategies.
- CTE/temp-table usage.
- Function rendering.

### 9.1. Do Not Snapshot Full SQL as a Contract

Generated SQL can change aliases, whitespace, or expression order without altering semantics. Tests comparing exact verbatim SQL can fail unnecessarily after an upgrade.

Instead, test:
- Results and data types.
- Rows read/written.
- Tenant/security predicates.
- Number of statements/round trips if required.
- Locking semantics.
- Execution plan/performance.
- Schema compatibility.

SQL snapshots can be useful for critical queries, but strip unstable parts such as aliases and formatting.

### 9.2. Custom Dialect

If the project subclasses `Dialect` or overrides SQL rendering, this is a high-risk area. APIs can change substantially across major versions; do not bring over an old subclass and only fix compile errors.

Check:
- Is a custom `Dialect` truly needed?
- Does the target's built-in `Dialect` already support the DB version?
- Can custom functions use a function contributor?
- Can custom SQL types use `JdbcType`/`TypeContributor`?
- Are pagination/locking/sequence overrides still needed?
- Does the new `Dialect` already support the native feature?

Prefer the target version's public extension points and test on a real DBMS.

## 10. Identifier Quoting, Naming, and Aliases

Table/column names can collide with reserved words or be quoted differently by `Dialect`. Native SQL hardcoding quoted names may fail if the schema or naming strategy changes.

Check:

- Implicit naming strategy.
- Physical naming strategy.
- Quoted identifiers and reserved words.
- Case sensitivity.
- Schema/catalog qualification.
- Generated aliases.
- Join table and foreign key names.

Do not rely on Hibernate-generated aliases outside the application; aliases are normally an implementation detail.

### 10.1. Native SQL Needs a Separate Inventory

Native SQL references real table/column names. If the naming strategy or DDL changes, HQL may still work while native SQL fails. Test all native queries against the target schema after migration.

## 11. Pagination, Sorting, and Fetch Joins

A query fetching a collection:

~~~java
select distinct o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
~~~

When combined with `setFirstResult`/`setMaxResults`, the SQL rows produced by the join can outnumber the root entities. Hibernate may have to paginate on the application side in some cases, reading too many rows.

### 11.1. Check Warnings and SQL

Use fail-fast configuration appropriate to the target version, such as `hibernate.query.fail_on_pagination_over_collection_fetch` where supported. Read logs to detect pagination over collection fetches.

### 11.2. Split ID Queries and Fetch Graphs

A pattern that can fit:

1. Query a page of root IDs with stable criteria/ordering.
2. Query the fetch graph for those exact page IDs.
3. Restore page order if needed.

Handle tenant scope, deleted rows, and concurrent changes between the two queries. If snapshot consistency matters, pick appropriate isolation/transactions.

### 11.3. Keyset Pagination

For large datasets, keyset pagination often avoids deep `OFFSET`s. Queries need stable sort keys and a unique tie-breaker. When upgrading Hibernate, check pagination syntax and SQL generated by the `Dialect`.

## 12. Bulk Mutations and SQL Strategy

HQL bulk `UPDATE`/`DELETE` is not equivalent to entity-by-entity operations. With inheritance mappings or mutations affecting multiple tables, Hibernate may require multiple statements or temporary table/CTE strategies depending on the `Dialect` and provider version.

Check:
- Rows actually affected.
- FK/cascade constraints.
- Version increments/optimistic checks.
- Stale Persistence Context state.
- L2/query cache cleanup.
- Audit events.
- Transaction rollback.
- SQL plan and locking.

A query compiling cleanly does not prove it still updates the right number of rows or preserves transaction semantics.

### 12.1. L1 State After Bulk DML

~~~java
entityManager.flush();

int changed = entityManager.createQuery(
        """
        update Product p
        set p.status = :next
        where p.status = :previous
        """
    )
    .setParameter("next", ProductStatus.ARCHIVED)
    .setParameter("previous", ProductStatus.ACTIVE)
    .executeUpdate();

entityManager.clear();
~~~

`clear()` detaches the entire Persistence Context; flush pending changes first if you need to keep them. Do not treat `clear` as invalidation for all application caches.

## 13. Test Behavior, Not Only Query Compilation

| Test group | What to verify |
| --- | --- |
| Entity selection | Entities, associations, and tenant are correct |
| Scalar projection | Java result type and `NULL` handling |
| DTO constructor | Argument order and types |
| Aggregate | `COUNT`/`SUM`/`AVG` return types and empty results |
| Parameters | Named/positional, null, enum, temporal |
| Functions | SQL rendering and return type |
| Joins | Optional associations and cardinality |
| Pagination | Root row count and stable ordering |
| Bulk DML | Affected count, L1, version, and audit |
| Native SQL | Schema names, JDBC types, and syntax |
| Locking | Lock clauses, timeout, and transaction outcome |
| Multi-tenant | No cross-tenant reads/writes |

### 13.1. Boundary Data

Add fixtures for:
- Zero rows and a single row.
- Multiple rows sharing the same sort key.
- `NULL` in optional attributes.
- Non-existent associations.
- Numeric boundaries/precision.
- Unicode/case/collation.
- Temporal boundaries/timezones.
- Old/new enum values.
- UUID/binary values.
- Tenants sharing local identifiers.
- Large batches and final pages.

## 14. Comparing SQL Before and After Upgrade

In test/dev environments you can enable:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
~~~

To see bind values, Hibernate 6 has a logging category for JDBC binding, typically `org.hibernate.orm.jdbc.bind` at `TRACE`. Verify the logger for your exact target version; bind logs can contain sensitive data, so enable them only under control.

Collect:
- Before and after SQL.
- Safe bind parameter types/values.
- Execution plans on the same DBMS and comparable data.
- Rows read/written.
- Latency and DB resource metrics.

### 14.1. Different SQL Does Not Mean a Wrong Query

Different aliases or join orders can still be correct. Conversely, nearly identical SQL does not guarantee identical behavior if JDBC type binding or transaction semantics changed.

Evaluate correctness and performance independently:

- **Correctness:** the query reads/writes the right data and preserves invariants.
- **Performance:** query plans, rows scanned, locks, round trips, and latency are acceptable.

## 15. Query Plans Can Change Even When SQL Looks Similar

The database optimizer picks a plan based on SQL, parameter types, statistics, indexes, cardinality, and DB configuration. Different type binding can cause the DB to pick a different plan or stop using an index as before.

Check:
- `EXPLAIN`/execution plans per DBMS.
- Index scan vs sequential/table scan.
- Join algorithms.
- Estimated vs actual row counts.
- Sort/hash memory and temporary spills.
- Lock waits.
- Parameter-sensitive plans.
- Latency at representative cardinalities.

Do not optimize based on overly small datasets; use production-like data and statistics.

## 16. Notable Areas When Migrating Hibernate 5 to 6

This is a map of areas commonly needing review in the migration guide, not an exhaustive list of every change in every 6.x release.

### 16.1. Jakarta Persistence Namespace

Hibernate 6 moved to the Jakarta Persistence ecosystem. `javax.persistence.*` imports must migrate to `jakarta.persistence.*` alongside compatible dependencies/frameworks.

This is a source/binary ecosystem change, not just query syntax. Check annotations, converters, entity listeners, Criteria, metamodels, validation integration, and third-party libraries.

### 16.2. Query API

Legacy APIs and overloads may change or be removed. Inventory usages of:
- `Session.createQuery`.
- `Session.createSQLQuery` and native query APIs.
- Legacy `org.hibernate.Query` vs `org.hibernate.query.Query`.
- `createSelectionQuery`/`createMutationQuery` in supporting versions.
- Query result typing and typed overloads.
- Query hints and parameter binding APIs.

Update per the migration guide instead of batch-renaming and assuming semantics remain identical.

### 16.3. HQL Engine and Semantic Checking

Hibernate 6 reorganized the query engine with a semantic query model and SQL AST. Legacy queries relying on lenient parsing/type inference may need updates. Prefer strongly typed queries, explicit joins, and precise parameter types.

### 16.4. Type System and Custom Types

Type extension APIs changed significantly. Check `UserType`, `BasicType`, `JavaType`, `JdbcType`, type contributors, binders/extractors, and SQL type codes. Test round-trips and query binding; successful compilation is insufficient.

### 16.5. Dialect and SQL Generation

Dialect APIs changed; built-in Dialects and SQL rendering may differ. If you have a custom `Dialect`, function registration, or custom SQL type, review them separately. Do not mechanically copy old subclasses.

### 16.6. SQL Aliases and Bind Logging

Aliases/formatting may change. Adjust SQL snapshot tests if they compare unstable details. Check logger categories and bind behavior for the new version.

## 17. Minor Upgrades Can Also Change Behavior

Not only major upgrades introduce behavioral changes. A bug fix in a minor release can alter:
- Query edge-case handling.
- SQL rendering for a `Dialect`.
- Locking or pagination.
- Type inference for an expression/function.
- Cache invalidation.
- Parameter binding.
- Schema tooling.

When reading release notes, search by query pattern, DBMS/`Dialect`, and issue IDs. Do not skip minor releases between current and target.

## 18. Controlled Upgrade Process

~~~mermaid
flowchart TD
    A["Pin current and target versions"] --> B["Read migration guide and release notes"]
    B --> C["Inventory queries, types and extensions"]
    C --> D["Migrate APIs and compile"]
    D --> E["Run query/type integration tests"]
    E --> F["Capture generated SQL and plans"]
    F --> G{"Correctness and performance acceptable?"}
    G -- No --> H["Fix query, mapping or Dialect integration"]
    H --> E
    G -- Yes --> I["Run DBMS and workload regression suite"]
    I --> J["Deploy gradually and monitor"]
~~~

### 18.1. Preparation

- Pin Hibernate, JPA, Spring Boot, JDK, and JDBC driver versions.
- Read relevant migration guides and release notes.
- Inventory queries, native SQL, functions, and custom types.
- Save baseline results/SQL/plans for critical queries.
- Prepare a production-like test DB.

### 18.2. API Migration

- Update the Jakarta namespace if required by the target.
- Fix changed Query APIs.
- Migrate custom types and `Dialect` extensions.
- Check framework BOM to avoid mixing Hibernate versions.
- Do not upgrade multiple dependencies independently without knowing the compatibility matrix.

### 18.3. Query Correctness

For each critical query:
1. Parse/execute on target Hibernate.
2. Verify result type.
3. Verify parameters and null handling.
4. Check joins, subqueries, and functions.
5. Check tenant/security predicates.
6. Check affected rows for mutations.
7. Check persistence context and cache.
8. Verify on a real DBMS.

### 18.4. SQL/Performance

- Capture SQL and bind types.
- Compare execution plans.
- Check index usage and row counts.
- Check pagination/fetch behavior.
- Check locking/transaction duration.
- Run workloads at production-like cardinalities.
- Document query regressions and rollback approaches.

### 18.5. Rollout

For large systems, upgrade by environment/canary. Monitor query latency, DB CPU, connection pools, error rates, deadlocks, timeouts, and slow query logs. Have a rollback plan compatible with schema/data migrations; do not assume reverting a dependency is enough if mappings/schemas changed.

## 19. Writing Tests Resilient Across Upgrades

A good test verifies the contract the application needs, rather than locking onto unstable implementation details.

### 19.1. Prefer Behavior Assertions

~~~java
assertEquals(expectedIds, actual.stream()
        .map(PurchaseOrder::getId)
        .toList());
~~~

SQL snapshot tests can be useful for critical queries, but normalize aliases/whitespace and separate semantic assertions from formatting.

### 19.2. Assert Result Types Clearly

~~~java
BigDecimal total = query.getSingleResult();
assertEquals(new BigDecimal("125.50"), total);
~~~

Avoid converting monetary values to `double` if the domain requires decimal precision. Define scale/rounding policy clearly.

### 19.3. Check NULL and Empty Results

A query can return an empty list, a `NULL` aggregate, or `NoResultException` depending on the API/method. Test separately so differing behaviors do not become service-layer bugs.

### 19.4. Test Every Supported DBMS

If the application runs on PostgreSQL and Oracle, do not test one `Dialect` and extrapolate to the other. Native SQL, function rendering, pagination, and type mapping need separate integration tests.

## 20. Release-Notes Reading Checklist for Query/Type/SQL

| Topic | Question |
| --- | --- |
| HQL grammar | Did any syntax in use change or get removed? |
| JPQL compliance | Does strictness/setting affect anything? |
| Semantic typing | Did comparisons, `CASE`, `COALESCE`, or function expressions change? |
| Result typing | Did typed queries, `Tuple`, DTOs, or aggregates change? |
| Parameters | Did null, enum, temporal, UUID, or positional/named binding change? |
| Custom functions | Did the function registry API/return type change? |
| Custom types | Did `UserType`/`JavaType`/`JdbcType`/binder/extractor change? |
| Dialect | Did built-in/custom `Dialect` APIs or SQL behavior change? |
| SQL generation | Did joins, aliases, casts, quoting, pagination, or locks change? |
| Bulk mutation | Did multi-table `UPDATE`/`DELETE` strategies change? |
| Fetching | Did fetch joins, batch fetching, or pagination change? |
| Caching | Did L1/L2/query cache cleanup and query spaces change? |
| Schema | Did DDL, sequences, identity, or column types change? |
| Diagnostics | Did logger categories, exception types, or SQL comments change? |

## 21. Common Errors When Upgrading

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| Old HQL fails to parse | Grammar/semantic checking changed | Read migration guide, write clearer queries |
| DTO projection cast fails | Constructor/selection type mismatch | Typed DTO/`Tuple` and tests |
| Null parameter binding fails | Type could not be inferred | Declare type or refine predicate |
| Enum query does not match | Inconsistent mapping/binding | Bind enum with right Java type, check column |
| UUID native query error | Different JDBC type/storage | Check schema, driver, and type mapping |
| Date range shifted | Temporal type/timezone/precision | Clarify Java/DB timezone contract |
| Function fails to run | Function registry/return type changed | Register per target API and test `Dialect` |
| SQL syntax error | Dialect rendering/old custom `Dialect` | Inspect generated SQL and `Dialect` |
| Query slower | Plan, parameter type, join, or index changed | `EXPLAIN` on production-like data |
| Wrong pagination | Collection fetch join | Split ID page and fetch graph |
| Bulk DML hits wrong rows | Mutation/tenant/version assumptions | Check affected count and SQL |
| Native mapping wrong | JDBC type/result extraction | Check scalar/entity mapping |
| SQL snapshot tests fail | Aliases/formatting changed | Assert behavior, normalize SQL |
| Custom type fails to compile | Type SPI changed | Port per `JavaType`/`JdbcType`/`UserType` docs |

## 22. Practice Exercises

### Exercise 1 — Query Inventory

An application has 150 repository methods, 20 native queries, 5 custom functions, and 3 custom `UserType`s. Establish a review priority order before a major upgrade.

### Exercise 2 — Typed Query

A query selects `id` and `status`, yet the code casts from `Object`. Refactor it to a DTO projection or `Tuple` and state the assertions.

### Exercise 3 — Parameter Inference

A native query binds `null` to a parameter in a predicate. Why might the type be ambiguous? Give two ways to handle it.

### Exercise 4 — Temporal Mapping

A query filtering `createdAt` is shifted by one hour after upgrading. Which Java types, timezone settings, JDBC types, and DB column definitions should you inspect?

### Exercise 5 — Function Registration

An application has a custom HQL function returning `BigDecimal`. List the function descriptor metadata to declare and tests on each `Dialect`.

### Exercise 6 — Implicit Join

An HQL path traverses an optional association. Why does SQL join semantics affect results? Rewrite using `LEFT JOIN` if root rows must be kept.

### Exercise 7 — Fetch Join Pagination

A query fetches a collection and calls `setMaxResults`. Why must you check SQL row counts and pagination strategy? Describe how to split the ID page and fetch query.

### Exercise 8 — SQL Aliases

After upgrading, SQL snapshots fail because aliases changed while results stayed identical. When should you update snapshots, and when should you test behavior?

### Exercise 9 — Custom UserType

A custom type compiles, yet reloaded data differs from the persisted value. Check binder, extractor, mutability, null handling, and JDBC type.

### Exercise 10 — Dialect

An application subclasses an old `Dialect` to render pagination and functions. Why should you not merely fix compile errors? List tests on a real DBMS.

### Exercise 11 — Bulk Mutation

A bulk `UPDATE` modifies entities with `@Version` and Envers. Why does compiling/executing successfully not prove versioning/audit semantics remain valid?

### Exercise 12 — Query Plan Regression

Post-upgrade SQL looks nearly identical to the old SQL yet runs 10x slower. Which parameter types, statistics, indexes, join plans, and bind values should you collect?

### Exercise 13 — Native SQL Compatibility

A native query hardcodes table/column names. The naming strategy or schema migration changed. Propose how to manage queries and integration tests.

### Exercise 14 — Multi-DBMS

An application supports PostgreSQL and Oracle, using functions, pagination, and UUIDs. Design a test matrix by Hibernate `Dialect` and JDBC driver.

### Exercise 15 — Rollout

Build a canary upgrade plan covering query metrics, SQL errors, deadlocks, connection pool, rollback, and schema compatibility.

**Hints:** (1) prioritize native/custom types/functions/bulk/fetch joins; (2) typed DTO/`Tuple`; (3) explicit type or explicit predicate; (4) `Instant`/`LocalDateTime`/timezone/precision; (5) arguments, rendering, return type; (6) optional association semantics; (7) page IDs first; (8) do not lock unstable aliases; (9) bind/extract round-trip; (10) `Dialect` SPI and SQL behavior; (11) bulk bypasses per-entity lifecycle; (12) execution plan and parameter types; (13) native SQL inventory; (14) test each DBMS; (15) staged rollout and monitoring.

## 23. References

- [Hibernate ORM 6.6 Migration Guide](https://docs.hibernate.org/orm/6.6/migration-guide/): changes when migrating to Hibernate 6.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): Query Language, basic types, custom types, fetching, caching, and Dialects.
- [Hibernate Query Language Reference](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html): grammar, expressions, joins, functions, subqueries, and mutations.
- [Hibernate ORM 6.6 Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/): query APIs, type system, `Dialect`, and extension points.
- [Jakarta Persistence Specifications](https://jakarta.ee/specifications/persistence/): JPQL, Criteria, typed queries, parameter binding, and result semantics.
- [Spring Boot Reference — Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html): dependency management and persistence integration.
- [PostgreSQL EXPLAIN Documentation](https://www.postgresql.org/docs/current/using-explain.html): reading query plans on PostgreSQL.

**Conclusion:** before upgrading Hibernate, read the migration guide and release notes for your exact version, inventory HQL/JPQL/Criteria/native queries, custom functions, custom types, and `Dialect` extensions. Verify query grammar, semantic typing, result types, parameter binding, and Java/JDBC/database mappings; then compare generated SQL and execution plans on a real DBMS. A compiling query does not prove result mapping, tenant scope, locking, bulk semantics, or performance remain intact. Prefer typed queries, explicit joins, explicit parameter types, and integration tests for critical queries. Proceed with rollout only after both correctness and performance contracts are confirmed.
