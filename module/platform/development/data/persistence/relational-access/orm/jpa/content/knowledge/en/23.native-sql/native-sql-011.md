# Evaluating Portability and Avoiding Unintended Provider Dependencies When Using Native SQL in JPA

**Native SQL** is a useful tool in Jakarta Persistence (JPA): instead of using only JPQL or the Criteria API, an application can send SQL directly to the database. This allows taking advantage of analytical queries, bulk update syntax, JSON features, locking mechanisms, or RDBMS-specific optimizations.

In return, **native query syntax and results generally carry much higher environment coupling than JPQL**. A query that runs on Hibernate + PostgreSQL might fail on EclipseLink + PostgreSQL, or run on Hibernate + MySQL while returning a different Java type. Even when a query works with one provider and one database, that does not prove it is **portable** or free of **unintended provider dependencies**.

This lesson, in the **Native SQL** chapter of the *Data Persistence Relational Access ORM JPA* module, focuses on three questions:

1. **What does the code depend on?** The JPA specification, the JPA provider, the SQL dialect, the JDBC driver, the schema, or infrastructure configuration?
2. **Is that dependency intentional?** Does the system truly need to run across multiple providers/databases, or simply avoid accidentally using vendor extensions?
3. **How should it be controlled?** Choosing appropriate abstractions, isolating vendor-specific SQL, normalizing results, designing tests, and documenting technical decisions.

> **Core takeaway:** Not every database or provider dependency is bad. The problem is **not knowing what you depend on**, letting vendor-specific SQL leak throughout business logic, and unexpectedly discovering that upgrading versions, swapping drivers, changing test environments, or switching databases breaks the system.

---

## 1. Distinguishing Five Layers of Portability

In JPA, “portable” is not a simple yes/no attribute. It spans multiple layers.

| Layer | Question to answer | Dependency examples |
|---|---|---|
| **JPA API** | Does the code use standard `jakarta.persistence` APIs? | `EntityManager.createNativeQuery` vs. Hibernate's `Session#createNativeQuery` |
| **JPA provider** | Is behavior identical across Hibernate, EclipseLink, or other providers? | How scalar types, aliases, entity hydration, and auto-flush are inferred |
| **Database / dialect** | Does the SQL run on PostgreSQL, MySQL, Oracle, SQL Server...? | `ILIKE`, `ON CONFLICT`, `LIMIT`, JSON operators |
| **JDBC driver & data types** | Are ResultSets and parameter bindings interpreted identically? | `COUNT(*)` returning a different `Number` subtype, UUID/JSON/Boolean |
| **Schema, configuration & ops** | Does the query rely on specific structures and settings? | Quoted identifiers, schema search paths, collations, timezones, isolation, indexes |

Example:

```java
Query query = em.createNativeQuery(
    """
    SELECT p.id, p.sku
    FROM catalog_product p
    WHERE p.name ILIKE ?1
    """);
```

Here:

- `EntityManager.createNativeQuery` is **standard JPA API**.
- `ILIKE` is syntax typically associated with **PostgreSQL**, not an SQL operator you can assume exists on every database.
- Scalar `id`/`sku` results depend on JDBC types and `ResultSet` behavior.
- The `catalog_product` table and `name` column are schema dependencies.
- If the application casts results via a provider-specific tuple transformer, it also introduces a provider dependency.

**API portability does not imply SQL portability.**

### 1.1. “Native” Does Not Mean Bypassing JPA Altogether

Even when the application supplies the SQL string, the JPA provider can still participate in:

- Managing transactions and the persistence context.
- Binding parameters.
- Mapping results to entities or scalars.
- Applying pagination via `setFirstResult`/`setMaxResults`.
- Handling flush mode prior to query execution.
- Applying result mappings.
- Translating exceptions.
- Passing hints down to JDBC or the database.

Therefore, you still need to understand the **JPA contract** even when SQL is completely hand-written.

### 1.2. Tie Portability to Deployment Goals

Two projects can make different choices:

**Project A:** Runs solely on PostgreSQL with Hibernate for years. Using SQL `ON CONFLICT` can be a sound choice as long as it is isolated, tested, and documented.

**Project B:** A packaged product must support PostgreSQL, MySQL, and Oracle. Putting SQL `ON CONFLICT` inside a shared service layer is a risk that must be removed or branched by dialect.

Thus, do not claim every native query must use “lowest-common-denominator SQL for all databases”. Define the **supported environment matrix**, then evaluate portability against that matrix.

## 2. Standard JPA, Provider Extensions, and SQL Dialects: Keep These Three Groups Separate

A codebase can mix all three:

```java
// Standard JPA:
Query query = em.createNativeQuery(sql);

// Provider extension:
org.hibernate.Session session =
    em.unwrap(org.hibernate.Session.class);

// Database-specific SQL:
String sql = """
    INSERT INTO catalog_product (id, sku)
    VALUES (?1, ?2)
    ON CONFLICT (sku)
    DO NOTHING
    """;
```

These create three distinct categories of dependencies:

1. **`jakarta.persistence.Query`:** standard JPA API.
2. **`org.hibernate.Session`:** Hibernate API, not part of the general JPA contract.
3. **`ON CONFLICT`:** PostgreSQL syntax in this illustration, not a standard SQL upsert supported uniformly by every database.

If an organization permits only standard JPA libraries in business modules, seeing `org.hibernate.Session` in a service signals a need for review. If an organization commits long-term to PostgreSQL, `ON CONFLICT` can be accepted inside the corresponding infrastructure module.

**Separating dependency sources leads to better decisions:** do not blame the provider when the query uses vendor-specific DB syntax, and do not rewrite SQL when the bug stems from how a provider maps a `ResultSet`.

## 3. Start with More Portable Options When Requirements Allow

In JPA, many tasks are well expressed in JPQL:

```java
List<Product> products = em.createQuery(
    """
    select p
    from Product p
    where p.status = :status
    order by p.createdAt desc, p.id desc
    """,
    Product.class
)
.setParameter("status", ProductStatus.ACTIVE)
.setMaxResults(100)
.getResultList();
```

An equivalent SQL statement in intent:

```sql
SELECT
    p.id,
    p.sku,
    p.display_name,
    p.unit_price,
    p.product_status,
    p.version,
    p.created_at
FROM catalog_product p
WHERE p.product_status = ?
ORDER BY p.created_at DESC, p.id DESC;
```

When a query only filters and sorts ordinary entities, **JPQL/Criteria API reduces coupling to physical table/column names and dialects**, while letting the provider emit SQL tailored to the configured database.

Suggested guide:

| Requirement | Tool to consider first |
|---|---|
| Reading mapped entities and associations | JPQL, Criteria API, `EntityGraph` |
| Dynamic queries with optional predicates | Criteria API or JPA-based query builders |
| Standard `COUNT`/`SUM`/`AVG` aggregations | JPQL aggregates |
| DTO projections over mapped attributes | JPQL constructor expressions |
| Simple entity batch DML | JPQL bulk `UPDATE`/`DELETE` if semantics fit |
| Window functions, recursive CTEs, or specialized JSON | Native SQL where supported |
| Atomic upsert by DB constraint | Dialect-specific SQL or DB API |
| Very large bulk imports | JDBC, batch APIs, or native SQL after measurement |
| Fine-grained locking, partitioning, or index hints | Native SQL designed and tested per database |

**You do not have to force every native query into JPQL.** When business logic relies on strong SQL features, deliberate native SQL is often clearer, faster, and less convoluted than working around entity graphs.

## 4. Running Example: `Product` and `Order`

Suppose we have tables:

```sql
CREATE TABLE catalog_product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL,
    product_status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

This DDL is intentionally simplified to focus on portability. RDBMS engines differ in `TIMESTAMP`, auto-generated keys, Boolean types, indexes, constraints, and migration syntax.

`Product` entity:

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "catalog_product")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(name = "display_name", nullable = false)
    private String name;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(name = "product_status", nullable = false)
    private ProductStatus status;

    @Version
    private Long version;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

Enum:

```java
public enum ProductStatus {
    ACTIVE,
    INACTIVE,
    DISCONTINUED
}
```

In most examples, `Product` is read from the DB. If a project needs to create `Product` instances, add constructors/domain methods, an ID generator, and appropriate transaction rules.

## 5. Evaluating Portability of the SQL String Itself

Compare two statements:

```sql
-- Query A: relatively common SQL syntax.
SELECT p.id, p.sku
FROM catalog_product p
WHERE p.product_status = ?
ORDER BY p.id;
```

```sql
-- Query B: uses PostgreSQL-specific operator.
SELECT p.id, p.sku
FROM catalog_product p
WHERE p.display_name ILIKE ?;
```

Query A has **lower syntactic coupling**. Query B uses `ILIKE`, so it should be flagged as PostgreSQL-dependent or have an alternative implementation.

A more widely supported function variant:

```sql
SELECT p.id, p.sku
FROM catalog_product p
WHERE LOWER(p.display_name) LIKE LOWER(?);
```

Yet **even `LOWER`/`LIKE` does not guarantee identical results across all DBs**:

- Collations and case-folding rules can differ.
- Unicode normalization and diacritics (such as Vietnamese accents) affect matching.
- Escaping `%` and `_` must be handled properly.
- Index usage depends on expression support and database engine.
- Parameter/driver types can alter the execution plan.

Distinguish **portable syntax** from **portable semantics**. Syntax understood by multiple engines does not guarantee matching results or performance.

## 6. SQL Features Commonly Causing Vendor Lock-In

| Feature / syntax | Common environment | Questions when switching DBs |
|---|---|---|
| `ILIKE` | PostgreSQL | Is there a case-insensitive equivalent matching project collation? |
| `ON CONFLICT ... DO UPDATE` | PostgreSQL and engines with similar syntax | What upsert syntax/protocol does the target DB support? |
| `ON DUPLICATE KEY UPDATE` | MySQL / MariaDB | Does an equivalent upsert preserve concurrency semantics? |
| `MERGE` | Several RDBMS engines | Are syntax and behavior when multiple rows match identical? |
| `RETURNING` | PostgreSQL and varying DB support | How can the provider/JDBC consume DML outputs? |
| `LIMIT ... OFFSET` | Widespread, not universal across all dialects | Use JPA pagination or per-DB variants? |
| `TOP` | SQL Server and some dialects | Does `FETCH FIRST` or JPA pagination work cleanly? |
| `FOR UPDATE SKIP LOCKED` | Modern DBs with varying support | How do locking, timeouts, isolation, and starvation behave? |
| `jsonb_path_query`, `->>` | PostgreSQL JSON/JSONB | Does the target DB have equivalent JSON types/functions/operators? |
| `JSON_EXTRACT` | Various JSON-capable engines | Do path syntax and returned scalar types match? |
| `DATE_TRUNC` | PostgreSQL and a few DBs | Does date/time truncation honor the required timezone? |
| `TRUNC` or `TO_CHAR` on timestamps | Oracle and related engines | Are functions and format models equivalent? |
| `NVL` / `IFNULL` | Oracle / MySQL and similar | Can `COALESCE` be used across targets? |
| Index hints like `USE INDEX` | Database-specific | Can hints be dropped for optimizer selection or isolated per strategy? |
| Recursive CTE `WITH RECURSIVE` | Many DBs with syntax/limit differences | Are keywords, types, or recursion limits different per DB? |
| Window function `ROW_NUMBER() OVER (...)` | Most modern DBs | Are frame/order semantics and null ordering consistent? |

This table is **not an exact version-support matrix**. Features are added, changed, or adjusted in syntax across releases. Before claiming support for DB X version Y, verify against official documentation and integration tests.

### 6.1. Even “Standard SQL” Is Not Guaranteed on Every Database

A construct can exist in the SQL standard while a target database omits it, implements it partially, or requires specific configuration. Define portability against **the specific databases and versions committed by the project**, rather than relying on the label “ANSI SQL”.

### 6.2. Specific Risks of Quoted Identifiers

Example:

```sql
SELECT "DisplayName" FROM "Product";
```

Quoted, case-sensitive identifiers are handled differently across databases, and quoting syntax itself is not identical everywhere (`"`, `` ` ``, `[ ]`).

In native SQL, not only query strings but **DDL and naming conventions** impact portability. Prefer consistent unquoted lowercase naming, avoid SQL reserved words, and quote identifiers only when truly necessary.

## 7. Standard JPA APIs Do Not Guarantee Portable SQL Logic

Code:

```java
List<?> rows = em.createNativeQuery(
    """
    SELECT id, sku
    FROM catalog_product
    WHERE display_name ILIKE ?1
    """
)
.setParameter(1, "%java%")
.getResultList();
```

uses standard `EntityManager` and `Query`. However, the SQL string itself remains database-dependent.

Ask both evaluation questions:

- **Does this API run on another JPA provider?**
- **Does this SQL string run on another database?**

Do not call code portable solely because all Java imports come from `jakarta.persistence`.

### 7.1. Separating SQL Errors from Provider Errors

Diagnostic flow:

```text
Query fails
     |
     v
Does the SQL run directly on the target database?
   /                                   \
  No                                   Yes
  |                                     |
  v                                     v
Check syntax,                     Check bind params,
schema, types, dialect            result mapping, provider
                                        |
                                        v
                                  Check driver/JDBC types,
                                  flush/context/transaction
```

Do not swap Hibernate for another provider trying to “fix a bug” when the real cause is PostgreSQL syntax executing against MySQL.

## 8. Native Query Parameters: Distinguishing Standard JPA from Extensions

In JPQL, named parameters are explicitly standardized:

```java
em.createQuery(
    "select p from Product p where p.sku = :sku",
    Product.class
).setParameter("sku", sku);
```

For **native SQL**, parameter portability differs. Taking a conservative approach, use JPA **positional binding** for native SQL when targeting multiple providers:

```java
Query query = em.createNativeQuery(
    """
    SELECT id, sku
    FROM catalog_product
    WHERE sku = ?1
      AND product_status = ?2
    """);

query.setParameter(1, requestedSku);
query.setParameter(2, "ACTIVE");
```

Verify the placeholder syntax forwarded to JDBC with your JPA/provider stack; some native environments use JDBC `?` markers while providers vary on numbered placeholders.

### 8.1. Named Parameters in Native SQL

Hibernate and some other providers support:

```java
em.createNativeQuery(
    """
    SELECT id, sku FROM catalog_product
    WHERE sku = :sku
    """
)
.setParameter("sku", requestedSku);
```

However, **do not treat named parameters in native SQL as a universal portability promise across all JPA providers**. Working in one provider does not mean the specification guarantees identical behavior everywhere.

If a team chooses named parameters for readability on a single supported provider, document this as an **intentional provider extension** and keep it inside the corresponding repository adapter.

### 8.2. Collection Parameters in `IN`

A common pattern:

```java
String sql = """
    SELECT id, sku
    FROM catalog_product
    WHERE id IN (:ids)
    """;

query.setParameter("ids", List.of(1L, 2L, 3L));
```

Do not assume **native SQL collection expansion** behaves like JPQL `IN :ids` across every JPA provider.

Ways to keep control:

1. Use JPQL collection parameters whenever possible.
2. When native SQL is unavoidable, use provider-specific list binding **documented** in the adapter.
3. Or generate exact positional placeholders from the validated list length and bind each scalar individually.
4. Short-circuit empty lists upfront to avoid generating `IN ()`.
5. Consider placeholder limits and query-plan impact for very large lists.

Example generating positional placeholders safely from validated input:

```java
public List<Long> findIds(EntityManager em, List<Long> ids) {
    if (ids.isEmpty()) {
        return List.of();
    }

    String placeholders = java.util.stream.IntStream
        .rangeClosed(1, ids.size())
        .mapToObj(i -> "?" + i)
        .collect(java.util.stream.Collectors.joining(", "));

    String sql = """
        SELECT id FROM catalog_product
        WHERE id IN (
        """ + placeholders + ")";

    Query query = em.createNativeQuery(sql);

    for (int i = 0; i < ids.size(); i++) {
        query.setParameter(i + 1, ids.get(i));
    }

    List<?> values = query.getResultList();
    return values.stream()
        .map(value -> ((Number) value).longValue())
        .toList();
}
```

Here placeholders are constructed from the **element count**, never by concatenating IDs into SQL. Scalar `Number` results still need verification against the driver and provider. Where `?1` syntax is unsupported as expected, the adapter must use a provider-guaranteed placeholder format.

### 8.3. Do Not Bind Table Names, Column Names, or `ORDER BY` Fields

```sql
SELECT * FROM ?1 WHERE ?2 = ?3
```

Value parameters cannot substitute SQL identifiers in standard JDBC.

To let callers choose sort fields, enforce a whitelist:

```java
String sortColumn = switch (sortKey) {
    case "name" -> "p.display_name";
    case "price" -> "p.unit_price";
    case "created" -> "p.created_at";
    default -> throw new IllegalArgumentException(
        "Unsupported sort key"
    );
};

String sql = """
    SELECT p.id, p.sku
    FROM catalog_product p
    ORDER BY
    """ + sortColumn;
```

This is **controlled dynamic SQL assembly**, not SQL injection, because fragments come strictly from trusted server literals. Filter values must still be bound via parameters.

## 9. Scalar Mapping: Do Not Depend on Implicit `Number` Subtypes

Native query:

```java
Object raw = em.createNativeQuery(
    "SELECT COUNT(*) FROM catalog_product"
).getSingleResult();
```

Some developers write:

```java
Long count = (Long) raw;
```

This creates an unnecessary dependency on the exact concrete type returned by the provider/driver. Even `COUNT(*)` can return different `Number` subclasses depending on DB, JDBC driver, provider, or configuration.

A variant more resilient to numeric subtype differences:

```java
Number countNumber = (Number) raw;
long count = countNumber.longValue();
```

Still, recognize its limits:

- If a count exceeds `long` range, `longValue()` can truncate.
- If the provider returns a non-`Number` object, it still fails.
- If an aggregate can be `NULL` (`SUM` on an empty set), handle `null`.
- When a fixed type is required, use a standard result mapping or explicit DTO mapping.

### 9.1. `@ColumnResult` Expresses the Desired Type

```java
@SqlResultSetMapping(
    name = "ProductCountMapping",
    columns = @ColumnResult(
        name = "product_count",
        type = Long.class
    )
)
```

SQL:

```sql
SELECT COUNT(*) AS product_count
FROM catalog_product;
```

`@ColumnResult(type=Long.class)` requests conversion per JPA result-mapping rules. Still test on your target provider/driver, and do not use it to mask values that cannot fit in the requested type accurately.

### 9.2. Booleans, UUIDs, JSON, and Temporal Types Are Less Portable Than Integers

Common types with frequent differences:

| Domain data | Common divergence points |
|---|---|
| Boolean | `BOOLEAN`, `BIT`, `TINYINT`, `0/1` integers, `'Y'/'N'` chars |
| UUID | Native `UUID`, `CHAR(36)`, `BINARY(16)` |
| JSON | `JSON`, `JSONB`, text strings, driver-specific JDBC objects |
| Timestamp | With or without timezone, millisecond/microsecond/nanosecond precision |
| Enum | Native DB enum, `VARCHAR`, integer ordinal, converter |
| Decimal | Precision/scale, `BigDecimal` formatting, overflow |
| Large objects | `BLOB`/`CLOB`/`byte[]`, streaming, transaction lifetime |

When a query returns **full entities**, JPA entity mappings apply through the provider. When a query returns **scalars**, you typically must receive and normalize types manually or configure `@ColumnResult`/`@ConstructorResult` explicitly.

A DTO boundary right after the repository should convert technical results into **stable Java domain types**, insulating business services from whether JDBC returned `BigInteger` or `Long`.

## 10. Entity Mapping: An Easily Overlooked Source of Provider Coupling

Native SQL returning an entity:

```java
String sql = """
    SELECT
        p.id,
        p.sku,
        p.display_name,
        p.unit_price,
        p.product_status,
        p.version,
        p.created_at
    FROM catalog_product p
    WHERE p.id = ?1
    """;

Product p = (Product) em
    .createNativeQuery(sql, Product.class)
    .setParameter(1, productId)
    .getSingleResult();
```

`createNativeQuery(sql, Product.class)` is standard JPA API, yet **ResultSet completeness** remains critical:

- Primary key `id` present.
- Persistent attributes needed for hydration present.
- `@Version` column present if optimistic locking is used.
- FK columns present if required by entity association mappings.
- Discriminator / secondary-table / subtype columns present for inheritance/secondary mappings.
- Column names or aliases aligned with metadata/result mappings.

### 10.1. Do Not Combine Partial `SELECT` with `Entity.class`

```java
em.createNativeQuery(
    "SELECT id, sku FROM catalog_product",
    Product.class
);
```

When `Product` maps `display_name`, `unit_price`, `status`, `version`, and `created_at`, this query **lacks sufficient columns for a complete entity**. Some providers offer extensions supporting partial loading, but do not treat that as a portable contract.

When only `id` and `sku` are needed, use a DTO or scalar projection.

### 10.2. Multi-Table JOINs: Duplicate Aliases Cause Ambiguous Mapping

```sql
SELECT p.*, o.*
FROM catalog_product p
JOIN order_line o ON o.product_id = p.id;
```

Both tables may share `id`, `created_at`, or other column labels. Providers can pick the wrong column or throw a mapping error.

If only `Product` is needed, select `p.*` when simple mapping applies — or better yet, list **every `Product` column explicitly**. If both entities are needed, define distinct aliases and an explicit result mapping.

### 10.3. Native `resultClass` Still Produces Managed Entities

Inside an active persistence context, a `Product` hydrated from a native entity query is a **managed entity**. It does not become a detached POJO merely because you wrote the SQL.

Therefore:

- `em.contains(p)` is normally `true` while managed in context.
- `@Version` and dirty checking apply when mutating managed state in a transaction.
- First-level caching may return an existing instance if that ID is already loaded.
- A native `SELECT` **does not automatically refresh** an already-managed entity.

These belong to the JPA lifecycle; do not misinterpret native SQL as unrelated to JPA entity management.

## 11. `@SqlResultSetMapping` Reduces Reliance on Alias Guessing

Suppose a query renames aliases to avoid column collisions:

```sql
SELECT
    p.id AS product_id,
    p.sku AS product_sku,
    p.display_name AS product_name,
    p.unit_price AS product_price,
    p.product_status AS product_state,
    p.version AS product_version,
    p.created_at AS product_created
FROM catalog_product p;
```

A standard JPA result mapping:

```java
@SqlResultSetMapping(
    name = "ProductResult",
    entities = @EntityResult(
        entityClass = Product.class,
        fields = {
            @FieldResult(name = "id", column = "product_id"),
            @FieldResult(name = "sku", column = "product_sku"),
            @FieldResult(name = "name", column = "product_name"),
            @FieldResult(name = "price", column = "product_price"),
            @FieldResult(name = "status", column = "product_state"),
            @FieldResult(name = "version", column = "product_version"),
            @FieldResult(name = "createdAt", column = "product_created")
        }
    )
)
```

Place the annotation on a scanned entity in the persistence unit, then run:

```java
List<?> values = em.createNativeQuery(
    sql,
    "ProductResult"
).getResultList();
```

Key points:

- `FieldResult.name` is the **Java persistent attribute name**.
- `FieldResult.column` is the **`ResultSet` column/alias**.
- `EntityResult.entityClass` identifies the entity to hydrate.
- Do not write `name = "display_name"` if the Java field is named `name`.
- Result mappings do not fix broken SQL, supply missing columns, or make vendor SQL portable.
- Complex mappings (composite FKs, inheritance, secondary tables) may impose additional provider-specific rules.

### 11.1. DTOs Are More Portable in Many Reporting Queries

When selecting only three columns:

```sql
SELECT
    p.id AS product_id,
    p.sku AS product_sku,
    p.unit_price AS product_price
FROM catalog_product p;
```

Instead of forcing a managed `Product`, define:

```java
public record ProductBrief(
    Long id,
    String sku,
    BigDecimal price
) { }
```

Use `@ConstructorResult`:

```java
@SqlResultSetMapping(
    name = "ProductBriefResult",
    classes = @ConstructorResult(
        targetClass = ProductBrief.class,
        columns = {
            @ColumnResult(name = "product_id", type = Long.class),
            @ColumnResult(name = "product_sku", type = String.class),
            @ColumnResult(
                name = "product_price",
                type = BigDecimal.class
            )
        }
    )
)
```

`ProductBrief` is not an entity and does not undergo dirty checking. The output contract is explicit and avoids relying on provider-specific partial entity loading.

### 11.2. DTO Mappings Still Require Contract Verification

`@ConstructorResult` depends strictly on parameter order and types. If the database returns a `DECIMAL` incompatible with the expected type, or an alias mismatches `@ColumnResult`, result mapping still fails.

**Standardizing types does not eliminate all risks; it concentrates them in one controlled mapping layer.**

## 12. Case Sensitivity and Alias Normalization: Subtle Failures

With:

```sql
SELECT p.id AS ProductId
FROM catalog_product p;
```

drivers and databases may report metadata labels using different case-folding rules, especially with quoted identifiers:

```sql
SELECT p.id AS "ProductId"
FROM catalog_product p;
```

If `@ColumnResult(name = "ProductId")` or `@FieldResult(column = "ProductId")` works on only one database, check the **actual `ResultSet` column labels** across supported databases and providers.

Risk-reduction practices:

1. Standardize alias naming conventions: `product_id`, `order_id`, `customer_name`.
2. Avoid quoted mixed-case aliases unless genuinely necessary.
3. Always assign explicit aliases in multi-table JOINs.
4. Use explicit mappings whenever aliases differ from mapped column names.
5. Write integration tests for queries with complex aliases.
6. Verify not only that SQL executes, but that Java fields hold accurate values.

## 13. Pagination: JPA APIs May Be Portable, SQL and Semantics Might Not Be

Instead of hardcoding:

```sql
SELECT ... FROM catalog_product
ORDER BY created_at DESC
LIMIT 20 OFFSET 40;
```

JPA allows:

```java
List<?> rows = em.createNativeQuery(
    """
    SELECT
        id, sku, display_name, unit_price,
        product_status, version, created_at
    FROM catalog_product
    ORDER BY created_at DESC, id DESC
    """,
    Product.class
)
.setFirstResult(40)
.setMaxResults(20)
.getResultList();
```

`setFirstResult` and `setMaxResults` are standard APIs enabling the provider to emit dialect-appropriate pagination. Still evaluate:

- Providers may struggle when rewriting complex native SQL (CTEs, `UNION`, functions, stored procedures).
- Different databases may select different execution plans.
- Large offsets remain slow despite valid syntax.
- Without a deterministic `ORDER BY`, pages can duplicate or skip rows.
- Collection JOINs can yield multiple SQL rows per entity identity, making “20 rows” different from “20 entities”.
- Combining hardcoded `LIMIT`/`OFFSET` inside native SQL with JPA pagination can produce unexpected interactions.

**API-level pagination portability does not guarantee business-correct pagination.**

### 13.1. Keyset Pagination Still Depends on Semantics

For sort order `created_at desc, id desc`:

```sql
SELECT
    id, sku, display_name, unit_price,
    product_status, version, created_at
FROM catalog_product
WHERE
    created_at < ?1
    OR (created_at = ?1 AND id < ?2)
ORDER BY created_at DESC, id DESC;
```

This illustrates keyset pagination. Even using common SQL operators, check:

- Can any sort column be nullable?
- Do timestamp precision and timezones remain consistent?
- Is the timestamp/ID comparison ordering deterministic?
- How do concurrent inserts/deletes affect page continuity?
- Does the database have a matching composite index?

Query logic and business outcomes still require testing even when every provider accepts the API calls.

## 14. Functions, JSON, and Custom Types: Late-Emerging Dependencies

A system starts with plain queries and later adds JSON filters:

```sql
-- PostgreSQL JSONB-specific example:
SELECT id, sku
FROM catalog_product
WHERE attributes_json ->> 'color' = ?;
```

New dependencies emerge:

- `JSONB` column type.
- `->>` operator.
- Representation of JSON null vs missing property.
- JSON indexing strategies.
- JDBC result type for JSON fields.
- JSON parameter binding, potentially needing vendor-specific types.

Do not scatter arbitrary JSON operators inside shared services expecting Hibernate/JPA to translate them into another database's JSON syntax.

### 14.1. Three Strategies When JSON Is Needed

**Option A — Embrace database commitment:** If PostgreSQL is the official choice, write a PostgreSQL adapter, document it, and test `JSONB` behavior thoroughly.

**Option B — Model as relational fields:** When attributes like `color` are critical portable filters, promote them to relational columns or explicitly mapped attribute tables.

**Option C — Capability abstraction:** Define a metadata query interface and implement each database adapter with its own syntax and indexes.

None is universally best; trade-offs span schema cost, latency, flexibility, and migration effort.

### 14.2. Booleans and UUIDs

Code containing:

```sql
WHERE is_active = TRUE
```

can behave differently where databases represent booleans using `BIT`, `NUMBER(1)`, or custom types. Likewise, UUIDs may live in `UUID`, `VARCHAR(36)`, or `BINARY(16)` columns.

Do not assume that because Java entities use `boolean` or `UUID`, native SQL parameters and `ResultSet` columns are automatically portable. Provider mappings and JDBC drivers dictate conversion rules.

## 15. Time, Timezones, and Precision: Valid SQL Can Still Produce Wrong Data

Report query:

```sql
SELECT COUNT(*)
FROM sales_order
WHERE created_at >= ?
  AND created_at < ?;
```

Basic syntax runs across many DBs, yet answers can still diverge due to:

- `TIMESTAMP` columns with or without timezone.
- Different driver conversions for `Instant` vs `LocalDateTime`.
- Differences in millisecond/microsecond/nanosecond precision.
- Mismatched session timezone vs database timezone.
- Whether business dates follow customer local timezones or UTC.
- Database collation/casts from Strings if parameters are bound with wrong types.

### 15.1. Reducing Coupling

- Define temporal types cleanly in the domain (`Instant` for absolute timestamps, `LocalDate` for business calendar dates).
- Use half-open intervals `[startInclusive, endExclusive)` for range filters.
- Standardize storage and read timezone policies.
- Bind proper Java/JDBC temporal types instead of concatenating date strings into SQL.
- Test boundary timestamps, DST transitions, and precision on target databases.
- Avoid functions like `DATE(created_at)` or `TRUNC(created_at)` in shared queries if they block indexes or introduce dialect coupling.

Java example computing range boundaries in a business timezone:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate day = LocalDate.of(2026, 11, 15);

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();
```

For native queries, still verify how `Instant` binds to SQL timestamp columns on your driver, provider, and schema. Computing clean `java.time` boundaries does not automatically solve JDBC mapping differences.

## 16. Native Queries and Transactions: Avoid Relying Implicitly on Auto-Flush

A JPA transaction may hold a modified managed `Product`:

```java
Product product = em.find(Product.class, productId);

// Assume Product has a domain method updating price.
product.changePrice(new BigDecimal("450000"));

Number count = (Number) em.createNativeQuery(
    """
    SELECT COUNT(*)
    FROM catalog_product
    WHERE unit_price >= ?1
    """
)
.setParameter(1, new BigDecimal("400000"))
.getSingleResult();
```

Question: Does the `COUNT` query observe the newly updated price?

The answer depends on:

- Whether a transaction is active and the `EntityManager` is joined to it.
- Flush mode (`AUTO` vs `COMMIT`).
- Whether the provider detects which tables the native SQL touches.
- When the provider flushes pending state.
- Database transaction isolation.
- Which API executes the native query.

Under `AUTO`, JPA requires queries to reflect relevant changes per contract, yet **how providers synchronize before native queries should not be assumed identical across all implementations**, especially when combined with provider-specific APIs, hints, or query synchronization settings.

### 16.1. When Explicit Synchronization Is Required

Within an active write transaction:

```java
product.changePrice(new BigDecimal("450000"));
em.flush();

Number count = (Number) em.createNativeQuery(
    """
    SELECT COUNT(*)
    FROM catalog_product
    WHERE unit_price >= ?1
    """
)
.setParameter(1, new BigDecimal("400000"))
.getSingleResult();
```

`em.flush()` explicitly pushes pending persistence context edits at an intentional point, avoiding total reliance on implicit auto-flush rules.

However:

- **Flush is not commit**.
- Queries in separate transactions do not automatically see uncommitted changes.
- Flushing can surface database constraint errors earlier.
- If an entity is already managed, a native entity query may return the stale managed instance rather than refreshing it.
- Without an active joined transaction, `flush()` throws an exception.

### 16.2. Do Not Rely on “Query Knows Affected Tables” Extensions Blindly

Some providers expose APIs declaring query spaces or tables for auto-flush and cache synchronization. Writing:

```java
org.hibernate.query.NativeQuery<?> query = em
    .createNativeQuery(sql)
    .unwrap(org.hibernate.query.NativeQuery.class);
```

and calling Hibernate synchronization methods introduces a Hibernate dependency outside standard JPA.

When using this capability, isolate it inside a **Hibernate adapter** and document the version and contract. Do not tie business services to Hibernate query interfaces unnecessarily.

## 17. Native Bulk `UPDATE`/`DELETE` Carries Lifecycle Coupling Risks

Example:

```java
int updated = em.createNativeQuery(
    """
    UPDATE catalog_product
    SET product_status = ?1
    WHERE product_status = ?2
    """
)
.setParameter(1, "INACTIVE")
.setParameter(2, "ACTIVE")
.executeUpdate();
```

Native DML sends SQL straight to the database rather than iterating in Java and calling setters across managed entities.

Consequences:

- Managed `Product` instances in the persistence context can retain stale state.
- Entity-level lifecycle callbacks do not run per row as with `em.remove` or dirty checking.
- `@Version` is not incremented automatically unless SQL performs it.
- JPA cascades do not apply per entity on native `UPDATE`/`DELETE`.
- Database constraints, FKs, and triggers still apply at the DB level.
- Affected row counts from `executeUpdate()` can vary in special dialect/driver cases.

### 17.1. Explicit Optimistic Versioning Example

When updating prices via native SQL, you may need:

```sql
UPDATE catalog_product
SET
    unit_price = ?1,
    version = version + 1
WHERE id = ?2
  AND version = ?3;
```

If affected rows equals 0, either the record is missing or the version changed; the service must decide whether to report a conflict, retry, or reload.

**Do not treat adding `version = version + 1` as a universal fix** for all mapping/version strategies. Align with provider optimistic-locking conventions and prevent stale managed instances from persisting afterward.

### 17.2. Intentional `clear()` / `refresh()`

```java
em.flush();
int rows = em.createNativeQuery(sql).executeUpdate();
em.clear();
```

`clear()` detaches **all** entities in the context. While effective at preventing stale reads after bulk SQL, it can discard unflushed edits or leave subsequent code holding detached references. Never sprinkle `clear()` arbitrarily into shared utilities.

### 17.3. Avoid Native Bulk Queries When JPQL Suffices

If all you need is:

```jpql
update Product p
set p.status = :newStatus
where p.status = :oldStatus
```

JPQL bulk DML reduces coupling to physical table and column names, though it still shares lifecycle and optimistic-locking limitations. Using JPQL does not absolve bulk operations from correctness checks.

## 18. Locking: Syntax Portability Differs from Concurrency Portability

A worker claims jobs from a database table:

```sql
SELECT *
FROM outbox_event
WHERE status = 'PENDING'
FOR UPDATE SKIP LOCKED;
```

Locking clauses like `FOR UPDATE SKIP LOCKED` are powerful yet vary across databases and versions. Even with identical syntax, lock wait semantics, transaction isolation, ordering, and row starvation can differ.

Never swap in another query simply because it “executes cleanly” without verifying claim semantics:

- Can two workers claim the same event?
- Is lock/claim atomic?
- If a worker crashes, does the event recover for retry?
- Are leases and fencing tokens needed?
- Are transaction durations bounded?
- Could starvation skip certain rows indefinitely?

### 18.1. JPA Lock Modes Cannot Replace All Native SQL Locks

For entity reads, JPA provides:

```java
Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);
```

This standard API expresses pessimistic write locking, yet:

- The database still determines actual locking semantics.
- Lock timeouts and hints are not enforced identically everywhere.
- Needs like `SKIP LOCKED` for worker queues may have no portable standard JPA equivalent.
- Do not assume `Query.setLockMode` on a **native SQL query** works or carries identical semantics across all providers like JPQL entity queries.

Whenever concurrency invariants matter, test under **real concurrent transactions against the target database**, rather than merely compiling Java or checking a single result set.

## 19. Query Hints: Standardized Calls Do Not Guarantee Identical Effects

JPA supports `Query.setHint(name, value)`. A common standard hint:

```java
Query query = em.createNativeQuery(sql)
    .setHint("jakarta.persistence.query.timeout", 3000);
```

This expresses a desired timeout in milliseconds under specification rules. Actual runtime enforcement depends on:

- Whether the provider honors and forwards the hint.
- Whether the JDBC driver supports statement cancellation/timeouts.
- Whether the database is blocked on locks or network I/O.
- Whether runtime, transaction manager, or request deadlines apply different timeouts.
- Whether the project uses legacy `javax.persistence.*` or `jakarta.persistence.*` hint names.

Some JPA hints **may be ignored silently** when unsupported, and vendor-specific hints follow their own naming and semantics.

### 19.1. Signs of Provider Lock-In in Hints

```java
query.setHint("org.hibernate.readOnly", true);
```

Hint names prefixed with `org.hibernate...` indicate a Hibernate-specific feature in certain versions/environments, not a standard JPA contract. Calling it via `Query.setHint` does not make it portable.

### 19.2. Keeping Control

- Prefer standard JPA hints whenever they meet requirements.
- Centralize vendor hints inside adapters/config and document the provider.
- Test **actual runtime behavior**, not merely that `setHint` throws no exception.
- Define fallbacks or limits when hints are unsupported.
- Monitor timeouts and SQL execution in production instead of trusting hints blindly.

## 20. Unwrapping Provider APIs: Use Deliberately and Isolate

`EntityManager.unwrap(...)` lets you access underlying provider objects when needed. Doing so **does not make the resulting API portable**.

Hibernate-specific example:

```java
org.hibernate.Session session =
    em.unwrap(org.hibernate.Session.class);
```

If a service needs a Hibernate native query transformer:

```java
org.hibernate.query.NativeQuery<?> nativeQuery =
    em.createNativeQuery(sql)
      .unwrap(org.hibernate.query.NativeQuery.class);
```

This can be version-sensitive, as Hibernate APIs evolve across major versions along with transformer and query options.

### 20.1. Contain Extensions Behind a Boundary

**Avoid:**

```text
CheckoutService  -> Hibernate Session/NativeQuery
ProductService   -> Hibernate-specific hint
ReportService    -> Hibernate scalar transformer
InventoryService -> Hibernate Session
```

**Prefer:**

```text
Business services
      |
      v
Repository interface / port
      |
      v
JPA adapter / Hibernate-specific adapter
      |
      v
Native SQL, provider hints, JDBC normalization
```

This shrinks the blast radius when switching providers or upgrading Hibernate. It does not remove migration effort entirely, yet **keeps dependencies visible and contained**.

## 21. Designing One Repository Port with Two Implementations

Suppose business logic searches products by keyword and returns a compact list.

Define a provider-agnostic contract:

```java
package com.example.shop.catalog;

import java.util.List;

public interface ProductLookup {
    List<ProductSummary> search(String keyword, int limit);
}
```

DTO:

```java
package com.example.shop.catalog;

import java.math.BigDecimal;

public record ProductSummary(
    Long id,
    String sku,
    String name,
    BigDecimal price
) { }
```

### 21.1. JPQL Implementation: Default Choice

```java
@Repository
public class JpaProductLookup implements ProductLookup {

    @PersistenceContext
    private EntityManager em;

    @Override
    @Transactional(readOnly = true)
    public List<ProductSummary> search(
            String keyword,
            int limit
    ) {
        int safeLimit = Math.min(Math.max(limit, 1), 100);

        String pattern = "%" +
            keyword.toLowerCase(Locale.ROOT) + "%";

        return em.createQuery(
            """
            select new com.example.shop.catalog.ProductSummary(
                p.id, p.sku, p.name, p.price
            )
            from Product p
            where lower(p.name) like :pattern
            order by p.id
            """,
            ProductSummary.class
        )
        .setParameter("pattern", pattern)
        .setMaxResults(safeLimit)
        .getResultList();
    }
}
```

This example uses Spring annotations (`@Repository`, `@Transactional`), which are outside standard JPA. The JPA body uses entity attributes and DTO constructor projection.

In production, add null/blank keyword handling, `%`/`_` escaping, authorization/tenant filters, and collation checks. Here the focus is the boundary between interface and adapter.

### 21.2. PostgreSQL-Specific Implementation When `ILIKE` Is Needed

```java
@Repository
public class PostgresProductLookup implements ProductLookup {

    @PersistenceContext
    private EntityManager em;

    @Override
    @Transactional(readOnly = true)
    public List<ProductSummary> search(
            String keyword,
            int limit
    ) {
        int safeLimit = Math.min(Math.max(limit, 1), 100);

        String sql = """
            SELECT
                p.id,
                p.sku,
                p.display_name,
                p.unit_price
            FROM catalog_product p
            WHERE p.display_name ILIKE ?1
            ORDER BY p.id
            """;

        List<?> rows = em.createNativeQuery(sql)
            .setParameter(1, "%" + keyword + "%")
            .setMaxResults(safeLimit)
            .getResultList();

        List<ProductSummary> results = new ArrayList<>();

        for (Object item : rows) {
            Object[] row = (Object[]) item;

            results.add(
                new ProductSummary(
                    ((Number) row[0]).longValue(),
                    (String) row[1],
                    (String) row[2],
                    (BigDecimal) row[3]
                )
            );
        }

        return results;
    }
}
```

**This adapter carries an intentional PostgreSQL dependency.** The DTO shields business services from SQL dialects, though JDBC scalar casts inside the adapter still require verification. `@ConstructorResult` can replace manual array indexing if provider/type support fits.

Activate one adapter per **explicit deployment configuration**, avoiding two active `@Repository` beans implementing the same interface without bean selection rules.

### 21.3. Comparing Both Adapters

| Characteristic | `JpaProductLookup` | `PostgresProductLookup` |
|---|---|---|
| Query form | JPQL | Native SQL with `ILIKE` |
| Names in query | Entity and Java properties | SQL table and column names |
| PostgreSQL syntax coupling | Not directly | Yes |
| Provider coupling | Lower, still needs testing | Native scalar mapping still needs testing |
| Business return type | `ProductSummary` | `ProductSummary` |
| Location of DB specifics | None | Inside the adapter |
| Switching databases | Mostly behavior/performance verification | Add or swap adapter |
| Requires real-DB tests | Yes | Especially important |

**An interface does not make SQL portable by itself.** It simply prevents dependencies from leaking into the business layer and contains the cost of change.

## 22. Dialect Adapter Strategy for Multiple Databases

If you must support two databases with different upsert syntax, do not scatter conditionals throughout services:

```java
if (dbVendor.equals("postgres")) {
    // ...
} else if (dbVendor.equals("mysql")) {
    // ...
}
```

Instead, define a port:

```java
public interface ProductUpsertPort {
    void upsertProduct(
        long id,
        String sku,
        BigDecimal price
    );
}
```

Adapter implementations can differ:

```text
ProductService
    |
    v
ProductUpsertPort
    |
    +-- PostgresProductUpsertAdapter
    |      INSERT ... ON CONFLICT ...
    |
    +-- MySqlProductUpsertAdapter
    |      INSERT ... ON DUPLICATE KEY UPDATE ...
    |
    +-- PortableJpaProductAdapter
           Alternative strategy by transaction/constraint
```

Crucially: **do not treat a SELECT followed by INSERT/UPDATE as an atomic upsert**. Two transactions can both see no row and attempt concurrent INSERTs, causing unique constraint failures. Where concurrency matters, adapters must use database-native atomic mechanisms or constraint-based retries with proper transaction boundaries.

### 22.1. Check Capabilities Instead of Guessing from Database Names When Needed

Sometimes design calls for explicit flags:

```text
supportsSkipLocked
supportsReturning
supportsJsonPath
supportsNativeUpsert
supportsWindowFunctions
```

Capabilities should reflect the verified database engines and versions actually supported in deployment and backed by tests. Never assume “PostgreSQL” or “MySQL” implies an unchanging set of features across all versions.

### 22.2. Do Not Over-Abstract Unnecessarily

If deployment is strictly committed to PostgreSQL long-term, a clearly named `Postgres...` repository adapter is enough. Do not invent multi-layered dialect frameworks full of empty interfaces just to chase an illusion of portability.

The goal is **intentional, bounded dependency**, not hiding every difference behind artificial abstractions.

## 23. Schemas and Migrations Are Part of Portability

A native query directly couples to physical structure:

```sql
SELECT p.sku, p.unit_price
FROM catalog_product p;
```

When a migration renames `unit_price` to `price_amount`:

- Entity mappings update via `@Column(name="price_amount")`.
- JPQL `p.price` remains untouched.
- Native SQL `p.unit_price` **must be updated**.

Thus, scattered native queries significantly increase schema refactoring costs.

### 23.1. Dependencies Beyond the Query String

- Identity / sequence / auto-increment syntax.
- Data types: `UUID`, `JSONB`, `TEXT`, `CLOB`, `BLOB`, timezone types.
- Partial indexes, expression indexes, computed columns.
- Triggers, stored procedures, and transaction semantics.
- Collations and character sets.
- Constraint deferrability and NULL uniqueness rules.
- Schema namespaces and search paths.
- Partitioning, table inheritance, views, materialized views.
- Quoted identifier capitalization.
- Database functions living in specific schemas or extensions.

Changing JPA providers on the same DB can still expose DDL/mapping quirks; changing DBs with the same provider exposes migration and dialect SQL differences.

### 23.2. Managing Migrations Across Supported Environments

Multi-DB projects can maintain dialect-specific migrations (with Flyway, Liquibase, or similar tools) or restrict DDL to practically shared subsets.

Never validate DDL solely on H2 and declare production PostgreSQL, MySQL, or Oracle compatible. Each target database requires its own migration and schema verification.

## 24. Testing Portability Against an “Environment Matrix”

Portability is a **testable requirement**, not merely a code-review opinion.

Sample matrix:

| Test configuration | Provider | Database | Purpose |
|---|---|---|---|
| A | Hibernate | PostgreSQL | Primary production configuration |
| B | EclipseLink | PostgreSQL | Evaluate provider coupling |
| C | Hibernate | MySQL | Evaluate SQL dialect/database compatibility |
| D | EclipseLink | MySQL | Verify provider + DB interaction if officially supported |

This matrix is illustrative. You do not need all four combinations if the product only officially supports Configuration A. Still, **state the tested scope clearly**; never use A as proof of compatibility for B, C, or D.

### 24.1. Verify at Least Four Outcome Layers

1. **SQL parse/execution:** SQL executes; tables, columns, and parameters match.
2. **Result mapping:** scalars/DTOs/entities receive exact expected types and values, not just zero exceptions.
3. **Semantics:** filtering, NULLs, sorting, duplicates, and concurrency match business rules.
4. **Operational behavior:** transactions, lock timeouts, isolation, and performance remain acceptable.

A test asserting only:

```java
assertDoesNotThrow(() -> query.getResultList());
```

is insufficient. The query may succeed while computing wrong sums, omitting tenant filters, or mapping the wrong `id` across a JOIN.

### 24.2. Fixtures Should Include Cases That Expose Differences

- Both `NULL` values and `0`.
- Unicode / Vietnamese diacritics and case variants.
- Multiple rows tied on sort keys.
- One-to-many JOINs producing duplicate rows.
- Enum, Boolean, UUID, and JSON columns.
- Timestamps near day/timezone boundaries.
- Large `DECIMAL` numbers and mixed scales.
- Entities with `@Version` and foreign-key associations.
- Multiple tenants and soft-deleted records.
- Concurrent inserts, upserts, and row locking.
- Empty result sets.

Such fixtures test **data correctness**, not merely syntactic validity.

## 25. Contract Tests for Repository Ports

When maintaining two adapters, run the same contract test suite against both:

```java
interface ProductLookupContract {

    ProductLookup lookup();

    void seedProducts();

    @Test
    default void returnsSameProductForExactKeyword() {
        seedProducts();

        List<ProductSummary> rows =
            lookup().search("Java", 20);

        assertTrue(rows.stream()
            .anyMatch(p -> p.sku().equals("BOOK-JAVA")));
    }
}
```

This is a JUnit-style skeleton; real suites need fixture setup/teardown, target test databases, and environment-specific `ProductLookup` wiring. Static imports and annotations are omitted to highlight the structure.

Add assertions covering:

- Ordering when `createdAt` or prices tie.
- Enforced result limits.
- Zero cross-tenant leakage.
- Zero duplicated `Product` rows across JOINs.
- Accurate `BigDecimal`/`Long` types.
- Empty keywords and wildcard characters.
- Unicode/collation behavior per application contract.

**Same contract, different implementations** immediately reveals where native SQL diverges semantically from JPQL.

### 25.1. Testcontainers Does Not Automatically Make Queries Portable

Testcontainers simplifies launching target database instances for integration tests, yet proper configuration still requires:

- Matching target DB version.
- Exact migrations.
- Real JDBC driver and JPA provider.
- Matching timezone and collation settings.
- Realistic fixtures and transaction boundaries.
- Behavioral assertions.

Do not run tests on H2 and treat them as valid proof for PostgreSQL simply because both speak SQL.

## 26. Portability Review: Context-Based Risk Assessment Matrix

To ground team reviews in concrete criteria rather than vague debate, use this qualitative assessment table.

| Criterion | Low | Medium | High |
|---|---|---|---|
| SQL syntax | Common features, tested on targets | Some dialect-variant functions | Dialect-specific syntax with no fallback |
| Provider API | Standard JPA only | Controlled hints | `unwrap`/provider APIs scattered across services |
| Result mapping | Explicit DTO/`@SqlResultSetMapping` | Few native scalar casts | Partial entities or guessed aliases |
| Type conversion | Basic JPA/JDBC types | Minor UUID/Boolean/temporal differences | Driver-bound JSON/custom types/LOBs |
| Schema coupling | Contained in one repository | Several DDL-coupled queries | Duplicated SQL across modules; brittle migrations |
| Transaction semantics | Documented contract and tests | Relies on auto-flush/lock timing | Unverified concurrency/lock assumptions |
| Test matrix | Covers committed targets | Covers primary prod DB only | Multi-DB claims with zero cross-DB tests |
| Security | Explicit tenant/permission filters | Partial reliance on provider filters | Native query bypasses authorization |

**Evaluate risk relative to project commitments.** PostgreSQL-specific SQL inside `PostgresOutboxAdapter`, verified with concurrency tests on PostgreSQL for a PostgreSQL-only deployment, can be an **accepted architectural choice**, not a bug.

### 26.1. Write a Concise Technical Decision Record

An *ADR* entry can capture:

```text
Decision: Use PostgreSQL ON CONFLICT for Product upserts.
Scope: PostgresProductRepository; not exposed to domain layer.
Reason: High-concurrency atomic upsert required.
Portability: Does not port directly to MySQL/Oracle.
Supported stack: Provider and DB/version listed in official matrix.
Tests: Duplicate SKU concurrency, rollback, retry behavior.
Fallback: Implement new adapter if another DB is added.
Owner: Catalog Team.
```

Such records immediately tell maintainers where coupling lives rather than forcing blind codebase searches during upgrades or migrations.

## 27. Distinguish Compile-Time Portability from Runtime Portability

Code compiles cleanly even with invalid SQL:

```java
String sql = """
    SELECT jsonb_path_query(attributes_json, '$.color')
    FROM catalog_product
    """;

em.createNativeQuery(sql).getResultList();
```

The Java compiler never parses SQL inside string literals. Even if the JPA provider validates metadata at startup, dialect compatibility and physical schema alignment often surface only at runtime.

### 27.1. Three Stages Where Errors Surface

```text
Java compilation
   |
   | checks JPA API signatures, Java types
   v
JPA provider query preparation
   |
   | may catch parameter / result mapping / hint issues
   v
Database execution
   |
   | validates SQL syntax, schema, types, locks
   v
Result hydration + transaction completion
   |
   | validates mapped fields, enums, IDs, commit
```

Many portability bugs appear **after compilation**, making integration tests on the target matrix indispensable.

### 27.2. Switching Providers Can Break Unchanged SQL

Keeping PostgreSQL and identical SQL while switching Hibernate to EclipseLink can expose:

- Different support for named native parameters.
- Different interpretation of result aliases.
- Different scalar type coercions.
- Different flush timing and hint handling.
- Different native mapping behavior for compound associations.
- Different paginated native query rewriting.
- Unavailable provider-specific custom types.

This is why **provider portability** is an independent axis from **database portability**.

## 28. Do Not Rely Unwittingly on First-Level Cache and Native Query Hydration

Example:

```java
Product first = em.find(Product.class, productId);

Product second = (Product) em.createNativeQuery(
    """
    SELECT
        id, sku, display_name, unit_price,
        product_status, version, created_at
    FROM catalog_product
    WHERE id = ?1
    """,
    Product.class
)
.setParameter(1, productId)
.getSingleResult();
```

The JPA persistence context manages entity identity. When both lookups share the same persistent identity in one context, they typically resolve to the exact same managed instance. Yet if another transaction updated the DB, a native `SELECT` does not automatically mean “refresh all persistent fields”.

**Mistake:** Using native SQL to “bypass the JPA cache”, then being surprised when getters still return old state.

To retrieve fresh state:

- Account for transaction isolation.
- Call `em.refresh(entity)` intentionally where appropriate.
- Or open a fresh `EntityManager`/transaction.
- Check whether pending edits need flushing or rollback.
- Never call `em.clear()` indiscriminately if managed edits remain.

The issue here is not a broken provider, but **expecting behavior outside the explicit JPA contract**.

## 29. Native SQL and Second-Level / Query Caches

Providers may enable second-level entity caches or query caches with provider-specific semantics.

Running a direct native `UPDATE catalog_product ...` does not always inform every cache layer accurately about which rows or entities changed, particularly when invoking external tools or raw JDBC/native APIs.

Risks:

- Serving stale entities from cache.
- Query caches remaining uninvalidated for touched tables.
- Native queries bypassing provider filters or cache synchronization.
- Invalidation behavior changing across JPA providers.

Mitigations:

1. Use standard contracts and consistent transaction/mapping designs.
2. Isolate native DML and document cache invalidation rules explicitly.
3. When needed, evict selectively using JPA's `Cache` API or provider cache APIs inside the adapter.
4. Test read-back after native DML under production-matching cache settings.
5. Never toggle caching blindly as a “fix” without understanding invalidation paths.

Standard API example:

```java
em.getEntityManagerFactory()
  .getCache()
  .evict(Product.class, productId);
```

Evicting the second-level cache neither clears the first-level persistence context nor handles every proprietary query cache; the two cache layers operate independently.

## 30. Security: Native SQL Can Bypass Application Conventions

A JPQL repository query might consistently include:

```jpql
where p.tenantId = :tenantId
  and p.deletedAt is null
```

By contrast, native SQL:

```sql
SELECT id, sku, display_name
FROM catalog_product;
```

running without tenant or soft-delete predicates leaks restricted data. Mapping results to `Product.class` does not automatically inject filters omitted from the native query.

Even if a provider offers entity filter annotations, do not assume they apply to every native SQL statement identically to JPQL.

### 30.1. Risk Reduction

- Obtain `authorizedTenantId` from a trusted security context.
- Enforce tenant and soft-delete predicates inside repositories/SQL per contract.
- When using DB Row-Level Security, verify session/transaction context initialization.
- Include at least two distinct tenants in integration tests.
- Audit native SQL across reads, bulk DML, and aggregate reports.
- Never treat aggregate metrics like `SUM(revenue)` as “non-sensitive” just because row details are omitted.

### 30.2. SQL Injection Is Also an Architectural Portability Problem

Never concatenate:

```java
String sql = "SELECT * FROM catalog_product WHERE sku = '" +
    userInput +
    "'";
```

Beyond injection vulnerabilities, string concatenation also breaks across differing DB quoting and escaping rules. Bind **values** via parameters and enforce whitelists for **identifiers and SQL fragments**.

## 31. Performance Portability: Running Correctly Does Not Mean Running Fast

A query can return identical results on PostgreSQL and MySQL while behaving very differently in performance due to:

- Table statistics and query optimizers.
- Index-only scans, covering indexes, bitmap scans.
- Join orders and join algorithms.
- Function-based index support.
- Cardinality estimates.
- Locking and MVCC mechanics.
- Collation and selectivity.
- CTE materialization vs inlining.
- Execution plan caching and parameter sniffing.

Example:

```sql
SELECT id, sku
FROM catalog_product
WHERE LOWER(display_name) LIKE ?;
```

may fail to use a standard index on `display_name`. One database may support expression indexes, while another needs generated columns or full-text indexes.

**Do not delete performance-critical native SQL purely because JPQL is “more portable” in syntax** if switching loses essential query capabilities. Benchmark both options and document the decision.

### 31.1. Benchmarking and `EXPLAIN` per Database

Practical checklist:

1. Prepare representative data volumes (never just 10 rows).
2. Execute queries through the real JPA/provider/driver stack.
3. Measure p50/p95 latency, rows scanned, memory, and network payload.
4. Inspect `EXPLAIN` / execution plans per database engine.
5. Verify index, partition, and hint usage.
6. Separate SQL execution time from entity hydration overhead.
7. Count extra SQL statements triggered by lazy associations.
8. Record plan and performance baselines across DB and provider upgrades.

Never assume an index or SQL hint yields identical gains on every database.

## 32. Structured Review Process Before Merging a Native Query

Follow a systematic checklist:

### Step 1 — Is Native SQL Truly Needed?

- Could JPQL or Criteria satisfy the requirement cleanly?
- Does the query rely on specialized JSON, window, recursive CTE, upsert, or locking features?
- If chosen for performance, do measurements and execution plans confirm the gain?

### Step 2 — Define the Target Matrix

- Which JPA providers are supported?
- Which database engines and versions are supported?
- Which JDBC driver and Java/Jakarta Persistence versions apply?
- Which schema, timezone, collation, and isolation settings matter?

### Step 3 — Isolate SQL-Specific Constructs

- Does it use `ON CONFLICT`, `ILIKE`, `RETURNING`, `JSONB`, or `SKIP LOCKED`?
- Does it rely on quoted identifiers, vendor functions, casts, or hints?
- Does it depend on views, triggers, or stored procedures?
- Are those specifics isolated in an adapter rather than scattered through services?

### Step 4 — Verify the `ResultSet` Contract

- Does it return an entity or a DTO?
- If an entity, are all IDs, `@Version`, FKs, and mapped columns selected?
- Are JOIN column aliases distinct?
- Are scalar numeric/temporal types explicitly normalized rather than guessed?
- Are `@SqlResultSetMapping` / `@ColumnResult` applied where helpful?

### Step 5 — Verify State and Transaction Semantics

- Does logic rely on implicit auto-flush?
- Could native DML leave managed entities stale?
- Are optimistic versioning and locking handled explicitly?
- How do query caches and second-level caches interact?
- Could concurrent transactions trigger race conditions?

### Step 6 — Verify Security

- Are tenant, ownership, and soft-delete filters included?
- Are any dynamic SQL fragments strictly whitelisted?
- Are all input values bound via parameters?
- Could SQL/parameter logs leak sensitive data?

### Step 7 — Verify Through Tests

- Do integration tests cover the supported DB/provider matrix?
- Do fixtures cover NULLs, duplicates, Unicode, boundary timestamps, and concurrency?
- Do assertions validate business correctness rather than just “no exception thrown”?
- Were query plans and latency verified for hot paths?
- Is intentional vendor coupling documented clearly?

## 33. Common Misconceptions

### 33.1. “Using the `EntityManager` API makes it portable”

**Insufficient.** Native SQL strings, aliases, JDBC types, and schemas can remain environment-coupled.

### 33.2. “Native SQL is never portable”

**Too absolute.** Many simple SQL statements run across multiple engines. Evaluate syntax, data types, and runtime behavior specifically instead of labeling all native SQL identically.

### 33.3. “JPQL is always faster — or always slower — than native SQL”

**False.** Performance depends on generated SQL, indexes, data distribution, and fetching strategy. Measure under real workloads.

### 33.4. “Because Hibernate supports it, Jakarta Persistence forces EclipseLink to support it”

**False.** Hibernate options and APIs may be proprietary extensions. Distinguish the Jakarta Persistence specification from provider extensions.

### 33.5. “Native SQL named parameters are just as portable as in JPQL”

**Do not assume this.** Named native parameters may be a provider extension; verify binding style against your target matrix.

### 33.6. “`IN (:ids)` with a `List` always works”

**False for portable native SQL.** Collection expansion is provider-specific or needs explicit adapter handling.

### 33.7. “`COUNT(*)` is always a `Long`”

**Uncertain in raw native scalars.** JDBC drivers and providers vary. Normalize via `Number` or a verified typed result mapping.

### 33.8. “`resultClass` hydrates cleanly even if `SELECT` omits a few fields”

**Not portable.** Entities require sufficient columns matching their mapping; use DTOs when selecting subsets.

### 33.9. “`SELECT *` is always safest”

**False in multi-table JOINs or complex mappings.** It risks duplicate aliases, excess payload, and missing secondary/inheritance columns.

### 33.10. “`@SqlResultSetMapping` makes SQL database-independent”

**False.** Mappings govern `ResultSet`→Java conversion; SQL syntax and schema coupling can still remain vendor-specific.

### 33.11. “A native JOIN automatically fetches associations”

**False.** SQL JOINs used in queries do not automatically define JPA fetch plans unless matching result mappings handle them.

### 33.12. “Native queries return detached POJOs”

**False when mapping to entities.** Results can become managed entities in the persistence context.

### 33.13. “Native queries always read fresh DB state, bypassing first-level cache”

**False.** Entity identity and managed state still apply; a native `SELECT` is not automatically a `refresh`.

### 33.14. “Bulk native `UPDATE` automatically increments `@Version`”

**Never assume this.** SQL must explicitly enforce version predicates and increments per mapping and business rules.

### 33.15. “Changing the provider dialect automatically rewrites all native SQL”

**False.** Dialects adjust ORM SQL generation and pagination/type rendering, not arbitrary hand-written PostgreSQL SQL strings.

### 33.16. “`LIKE`/`LOWER` behaves identically across all DBs”

**False.** Collations, Unicode handling, and index support create semantic and performance differences.

### 33.17. “Passing on H2 proves production compatibility”

**False.** H2 has its own compatibility modes and semantics; test against the real target DB and provider.

### 33.18. “Compiling cleanly in Java means the query is valid”

**False.** Native SQL strings are not checked by the Java compiler; many bugs appear only at runtime on the DB.

### 33.19. “Having an adapter interface eliminates vendor lock-in”

**False.** Adapters only isolate coupling. Migrating databases still requires writing and testing new implementations and migrations.

### 33.20. “Maximum portability is the top goal of every project”

**Not always.** Single-DB products can reasonably prioritize database features and performance when coupling is documented, tested, and isolated.

### 33.21. “Provider filters always apply to native SQL”

**Never assume this.** Enforce tenant, soft-delete, and authorization filters under an explicitly tested contract.

### 33.22. “The query timeout hint guarantees SQL cancels to the exact millisecond”

**No guarantee.** Providers, drivers, DB engines, and transaction timeouts all influence cancellation behavior.

### 33.23. “Native SQL with `setMaxResults` always paginates 20 distinct entities”

**Uncertain when JOINs emit multiple rows per entity.** Paginate at the proper grain.

### 33.24. “After a native bulk update, all managed entities sync immediately”

**False.** The persistence context can go stale; apply proper flush, clear, refresh, and context boundaries.

## 34. Practice Exercises

### Exercise 1 — Classifying Dependencies

```java
em.createNativeQuery(
    "SELECT id FROM catalog_product WHERE display_name ILIKE ?1"
);
```

**Question:** Which part is standard JPA, and which part is database-dependent?

**Hint:** `createNativeQuery` is standard JPA API; `ILIKE` is SQL-dialect-specific.

### Exercise 2 — Comparing Portability with JPQL

A query only filters `Product` by `status` and sorts by `createdAt`.

**Question:** Should native SQL be preferred?

**Hint:** Without specialized SQL or proven performance needs, JPQL or Criteria reduces schema and dialect coupling.

### Exercise 3 — Hidden Provider Dependency

```java
em.createNativeQuery(sql)
  .unwrap(org.hibernate.query.NativeQuery.class);
```

**Question:** Is this portable between Hibernate and EclipseLink?

**Hint:** No. Unwrapping to a Hibernate-specific class needs isolation in an adapter and explicit documentation.

### Exercise 4 — Scalar Types

```java
Long count = (Long) em
    .createNativeQuery("SELECT COUNT(*) FROM catalog_product")
    .getSingleResult();
```

**Question:** What is the potential bug?

**Hint:** JDBC/providers can return another `Number` subtype. Use `Number` or a verified typed result mapping.

### Exercise 5 — Native `IN` List

```java
em.createNativeQuery(
    "SELECT id FROM catalog_product WHERE id IN (:ids)"
).setParameter("ids", List.of(1L, 2L));
```

**Question:** Can this be treated as portable by default?

**Hint:** No. Native named parameters and list expansion require verification/provider adapters, or explicit scalar positional bindings.

### Exercise 6 — `ResultSet` Aliases

SQL:

```sql
SELECT id AS product_id, display_name AS product_name
FROM catalog_product;
```

**Question:** What goes wrong if mapping to a full `Product` entity?

**Hint:** Required mapped columns are missing and aliases differ from mapping defaults. Select all needed columns with explicit `@FieldResult`, or use a DTO if only two columns are needed.

### Exercise 7 — Upsert

Snippet:

```sql
INSERT INTO catalog_product (id, sku)
VALUES (?, ?)
ON CONFLICT (sku) DO NOTHING;
```

**Question:** What should you do if the application must also support MySQL?

**Hint:** Define a dialect adapter/capability preserving atomicity and concurrency with tests, rather than replacing `ON CONFLICT` with a non-transactional check-then-insert.

### Exercise 8 — Unicode

You need case-insensitive search over Vietnamese text with diacritics using `LOWER(name) LIKE LOWER(?)`.

**Question:** Does this guarantee identical semantics across all databases?

**Hint:** No. Check collations, normalization, wildcard escaping, and test against Vietnamese fixtures.

### Exercise 9 — Managing Timestamps

A system aggregates orders per day in Vietnam's timezone.

**Question:** What must be tested when switching databases?

**Hint:** `ZoneId`, `Instant` conversion, timestamp column type, fractional precision, `[start, end)` bounds, and session timezone.

### Exercise 10 — Native Bulk `UPDATE`

A query updates `unit_price` directly via SQL while a `Product` with the same ID is managed.

**Question:** Can reading the managed `Product` still show the old price?

**Hint:** Yes. Native DML does not update already-managed JPA instances via dirty checking; apply an explicit context synchronization strategy.

### Exercise 11 — Row Locking

Workers claim outbox events using `FOR UPDATE SKIP LOCKED`.

**Question:** What should be tested beyond checking that the query compiles and runs?

**Hint:** Run concurrent workers, verify zero duplicate claims, timeouts, crash/retry recovery, isolation levels, and starvation on the target DB.

### Exercise 12 — Query Hints

`query.setHint("org.hibernate.readOnly", true)`.

**Question:** Why flag this in a dependency review?

**Hint:** The hint name is provider-specific; its meaning and support can change across providers and versions.

### Exercise 13 — Pagination API

A native query joins `Product` to `OrderLine` and applies `setMaxResults(20)`.

**Question:** Does this guarantee returning 20 distinct `Product` entities?

**Hint:** No. The JOIN can multiply rows per product; paginate at the `Product` ID grain before hydrating entities.

### Exercise 14 — Renaming a Column

A migration renames `unit_price` to `price_amount` while the Java field remains `price`.

**Question:** What breaks and needs updating?

**Hint:** Update `@Column` mapping and every native SQL query referencing the physical column name. JPQL `p.price` can remain unchanged.

### Exercise 15 — Testing Providers

A query succeeds on Hibernate/PostgreSQL, and the team claims support for EclipseLink/PostgreSQL.

**Question:** Is there sufficient evidence?

**Hint:** No. Run integration/contract tests on EclipseLink, checking named parameters, result mappings, pagination, flush timing, and hints.

### Exercise 16 — Multiple Tenants

A native SQL report omits the `tenant_id` filter and returns only a `SUM`.

**Question:** Is this a security vulnerability?

**Hint:** Yes. Aggregates can leak other tenants' data; enforce tenant predicates or DB RLS from a trusted security context.

### Exercise 17 — Intentional Coupling

A PostgreSQL-only product uses `JSONB` queries inside `PostgresCatalogRepository` with tests.

**Question:** Must `JSONB` be removed just to be “portable”?

**Hint:** No. Evaluate against environment commitments; documenting, isolating, and testing it makes the coupling intentional and manageable.

### Exercise 18 — SQL Function Without Index

`WHERE LOWER(display_name) LIKE ?` becomes slow on a new database engine.

**Question:** Is valid SQL execution enough to call portability acceptable?

**Hint:** No. Consider performance portability; evaluate execution plans, expression indexes, and collation strategies per database.

### Exercise 19 — Entity Identity

A native query returns `Product #100`, which is already managed.

**Question:** Is this a fresh detached snapshot?

**Hint:** No. First-level cache/entity identity still applies; use `refresh`, a new context, and proper isolation if you need fresh state.

### Exercise 20 — Risk Assessment Comparison

Evaluate two designs:

- A: JPQL filtering by status, returning `ProductSummary` DTOs, tested on two DBs.
- B: Native SQL using JSON operators, named parameters, a custom Hibernate transformer inside the service layer, tested only on H2.

**Hint:** A exhibits much higher portability under this matrix. B carries heavy database/provider coupling and test blind spots; if JSON features are genuinely needed, isolate them inside an adapter and test on the real target database.

## 35. Checklist Before Accepting a Provider/Database Dependency

A native query is responsibly managed when the team can clearly confirm:

- [ ] **Why is native SQL needed?** A concrete technical or business reason exists.
- [ ] **Which providers are supported?** Versions and configurations are documented.
- [ ] **Which databases are supported?** Target versions and migrations match.
- [ ] **Is SQL-specific syntax identified?** Functions, JSON, locking, upserts, pagination, hints.
- [ ] **Are provider extensions isolated?** No `org.hibernate.*` leaking into business services.
- [ ] **Is the result mapping explicit?** Full entity columns or clear DTO/scalar contracts.
- [ ] **Is parameter binding safe?** Values bound via parameters; structural identifiers whitelisted.
- [ ] **Are NULL, numeric, UUID, Boolean, and temporal mappings tested?**
- [ ] **Is alias/quoted identifier behavior tested?**
- [ ] **Are native DML and persistence context interactions handled?** Versioning, flush, clear, cache.
- [ ] **Are concurrency and locking tested on the real DB when applicable?**
- [ ] **Are tenant, authorization, and soft-delete filters preserved?**
- [ ] **Are pagination and sorting deterministic without unintentional entity duplication?**
- [ ] **Do integration tests reflect the committed target matrix?**
- [ ] **Was a performance baseline measured for hot-path queries?**
- [ ] **Is there an ADR/documentation record with migration guidance when vendor coupling is accepted?**

This checklist is meant for engineering review, **not as automated test output for any specific project**.

## 36. Summary

Key principles to remember:

1. **Portability spans multiple axes:** JPA API, JPA provider, database dialect, JDBC types, schema, and operational semantics.
2. **`EntityManager.createNativeQuery` is standard API**, yet the SQL string inside can still depend on PostgreSQL, MySQL, Oracle, or SQL Server.
3. **Do not confuse syntactic portability with semantic or performance portability.** `LOWER`/`LIKE` running cleanly does not imply matching collations or index plans.
4. **Prefer JPQL/Criteria** for standard entity and association queries; reserve native SQL for clear needs.
5. **Avoid accidental reliance on provider extensions** such as native list binding, proprietary query transformers, vendor hints, implicit auto-flush spaces, or scalar type coercion.
6. **When using `unwrap` or `org.hibernate.*`, isolate them in adapters** and record rationale, provider/version, tests, and fallbacks.
7. **Entity-mapped ResultSets must supply complete columns** covering IDs, versions, FKs, attributes, and inheritance; select subsets via DTOs instead.
8. **`@SqlResultSetMapping` standardizes alias and type mapping**, without making vendor-specific SQL portable.
9. **Native bulk DML can leave the persistence context stale** and bypasses entity-level lifecycle and `@Version` semantics.
10. **JPA pagination and hints do not replace testing on target dialects**, especially for complex queries, collection JOINs, and locking.
11. **Protect native SQL from injection and missing tenant/soft-delete predicates**; provider filters do not protect every query automatically.
12. **Validate portability via integration and contract tests across the committed matrix**, not merely Java compilation or H2.
13. **Intentional, isolated, well-tested vendor dependencies are completely valid.** Avoid fake abstractions for single-database deployments.
14. **Document architectural decisions** so future provider upgrades, driver swaps, or database migrations have clear boundaries.

**Conclusion:** Evaluating Native SQL portability in JPA is not about forbidding vendor-specific capabilities, but about **identifying dependency sources accurately, committing to a clear support matrix, and isolating intentional differences**. Use standard JPA where it fits; whenever native SQL or provider APIs are justified, place them in infrastructure adapters, standardize result mappings, enforce transaction and security invariants, and verify against real databases and providers. That lets your application harness SQL power without allowing hidden coupling to dictate your JPA architecture.
