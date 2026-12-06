# Evaluating Portability and SQL Testing for Each Mapping Extension

In **advanced mapping** for Hibernate ORM, extension annotations and APIs solve requirements beyond standard Jakarta Persistence mappings: computing properties via SQL expressions, transforming column data on read/write, storing JSON, applying dynamic filters, mapping entities from subqueries, customizing joins, soft deletes, or tuning association fetching.

These tools are valuable because they bring mapping logic closer to actual database capabilities. Yet the more you rely on Hibernate- or DBMS-specific constructs, the higher the risk of **version coupling, SQL dialect coupling, DDL discrepancies, and runtime behavioral differences**.

Consequently, the question when choosing an extension is not merely:

> "Does this annotation work on my machine?"

but rather:

> "Which contracts does it depend on, what SQL statements does it generate, are they accurate on the real database, and what must be tested before upgrading or migrating platforms?"

This lesson presents a repeatable evaluation framework for any Hibernate extension, then applies it to common mapping categories. The goal is **choosing the right dependency level** and building **SQL test evidence**, not avoiding every Hibernate-specific feature.

## 1. What Does "Portability" Mean for a Mapping?

A feature working on Hibernate + PostgreSQL today is not guaranteed to behave identically if the project:

- Upgrades Hibernate ORM from one version to another.
- Switches Jakarta Persistence providers, e.g. moving off Hibernate to another implementation.
- Switches databases from PostgreSQL to MySQL, SQL Server, or Oracle.
- Upgrades the DBMS version while keeping the same JDBC driver.
- Changes JDBC drivers, connection pools, or parameter binding behavior.
- Moves from Hibernate schema auto-generation to Flyway/Liquibase.
- Shares the same entity across multiple database dialects.
- Runs integration tests on H2 while production runs PostgreSQL.
- Changes write paths from managed entities to HQL bulk updates or native SQL.

"Portability" therefore has **multiple dimensions**, not a single boolean flag.

| Evaluation Dimension | Question to Answer |
|---|---|
| **API/provider portability** | Does the mapping belong to standard Jakarta Persistence or only Hibernate? |
| **Hibernate version portability** | Do annotations, attributes, and behavior change across ORM versions? |
| **SQL/dialect portability** | Do SQL fragments use ANSI SQL or DBMS-specific functions/types? |
| **Schema portability** | Can columns, constraints, indexes, generated columns, and triggers be created/migrated on another DB? |
| **Runtime semantics** | Are null handling, collation, timezones, JSON comparisons, precision/scale, locks, and cascades identical? |
| **Performance portability** | Even if the query runs right, does the execution plan stay acceptable on the new database? |
| **Data portability** | Can stored data still be read after changing representations, converters, or DB types? |
| **Operational portability** | Do backups, migrations, caching, transactions, and observability need changes? |

For example, `@Formula("price_cents / 100.0")` may be handled well by Hibernate on multiple DBMSs. Replacing that expression with a PostgreSQL-specific function sharply reduces DB portability even though the Java annotation remains unchanged.

### Classifying Dependency Levels

To stay consistent, classify each mapping into four levels:

| Level | Dependency Type | Examples | Default Action |
|---|---|---|---|
| **P0 — Standard JPA** | Annotations/semantics in Jakarta Persistence | `@Column`, `@Convert`, `@OneToMany` | Test on target provider/DBMS because SQL differences still exist |
| **P1 — Hibernate-specific, minimal custom SQL** | Uses Hibernate APIs without necessarily embedding raw SQL | `@BatchSize`, certain fetch strategies | Test on Hibernate upgrades and measure SQL |
| **P2 — Hibernate + SQL dialect** | SQL expressions or schema syntax used by extension | `@Formula`, `@ColumnTransformer`, `@Check` | Test directly against every supported dialect |
| **P3 — DBMS-specific capabilities** | JSON operators, triggers, proprietary functions, collations, partial indexes | Formula calling `jsonb_extract_path_text` | Requires migration/fallback plans and DB-specific tests |

This is a **practical evaluation scale**, not official Hibernate terminology. A single annotation can fall at different levels depending on usage—for instance, `@Formula("a + b")` is far less database-coupled than `@Formula("custom_pg_function(a)")`.

## 2. Flow from Mapping to SQL and Database

```mermaid
flowchart TD
    A["Java Entity\nJPA + Hibernate annotations"] --> B["Hibernate metadata"]
    B --> C["HQL / Criteria / entity lifecycle"]
    C --> D["SQL AST, dialect, and SQL generation"]
    D --> E["JDBC bind / ResultSet mapping"]
    E --> F["DBMS executes SQL"]
    B --> G["Schema tooling / migration design"]
    G --> H["Actual tables, types, indexes, constraints"]
    H --> F
    F --> I["Results, locks, errors, execution plan"]
```

Two observations:

**First**, Hibernate can validate a mapping at the Java level while failures only surface when actual SQL executes. A function name in `@Formula` might not exist on the target database, or a `@ColumnTransformer(write=...)` expression might receive an incompatible parameter type.

**Second**, Hibernate bootstrapping cleanly does not prove production DDL is right. With schema generation disabled, the database can still lack constraints, types, or triggers that the mapping implicitly assumes. To be sure, verify **the actual applied schema**.

### One Extension Can Affect Multiple Types of SQL

For instance, a JSON field can affect:

- DDL: `JSONB`, `JSON`, `CLOB`, or another column type.
- INSERT: binding objects/strings/binaries with the right JDBC type.
- SELECT: reading data and deserializing.
- UPDATE: dirty checking and payload rewrites.
- HQL predicates: dialect-specific JSON functions or operators.
- Indexes: GIN/functional indexes vs. standard indexes.
- Migrations: evolving JSON structure across app versions.

Testing merely "persist then find works" is therefore insufficient; exercise the actual usage paths.

## 3. Process for Evaluating an Extension Before Adoption

For each extension, keep a short technical profile covering:

1. **Business need:** Why aren't standard JPA mappings enough?
2. **Scope of application:** Field, entity, association, collection, schema, or fetch plan?
3. **API contract:** `jakarta.persistence` or `org.hibernate.annotations`? Minimum version?
4. **SQL fragments and dialect:** Any raw SQL, functions, JSON operators, casts, temporal functions, collations, or custom schema objects?
5. **Read/write behavior:** INSERT, SELECT, UPDATE, DELETE, bulk DML, lazy loading, caching.
6. **DDL/migrations:** Which tables, types, indexes, constraints, or generated values must physically exist?
7. **Semantics:** NULLs, case sensitivity, timezones, precision, concurrency, and error paths.
8. **Performance:** SQL statement counts, columns, joins, UNIONs, cardinality, round-trips, and execution plans.
9. **Testing strategy:** Which data assertions, SQL captures, and database versions?
10. **Alternatives and exit path:** Can it move to standard JPA, DB views, converters, service queries, or simpler schemas?

### Decision Record Template

```text
Feature:
Business requirement:
JPA-standard alternative:
Hibernate version:
Supported DBMS and version:
Generated/embedded SQL:
Required schema objects:
Read behavior:
Write behavior:
Bulk/Native SQL behavior:
Null/Unicode/timezone considerations:
Cache and concurrency:
Integration tests:
SQL assertions:
Migration/rollback strategy:
Owner and review date:
```

A template like this prevents specialized annotations from lingering for years with no one knowing why they exist or daring to upgrade Hibernate.

## 4. Quick Matrix for Common Mapping Extensions

| Extension | Primary Dependency | SQL/DDL to Observe | Notable Risks |
|---|---|---|---|
| `@Formula` | Hibernate + SQL expression | SELECT and projections | Functions/dialect, recomputation, subquery cost |
| `@ColumnTransformer` | Hibernate + SQL read/write expressions | SELECT/INSERT/UPDATE | Asymmetric conversion, parameter binding, rounding |
| `@JdbcTypeCode(SqlTypes.JSON)` | Hibernate + dialect/driver JSON support | DDL, JDBC bind, JSON queries | Driver representations and cross-DB operators |
| `@Type` / `UserType` | Hibernate SPI | Binding, extraction, caching, dirty checking | SPI changes, mutability, type mapping |
| `AttributeConverter` | Standard JPA, though representation is a data contract | DDL type and JDBC values | Changing converter breaks reading historical rows |
| `@SQLRestriction` | Hibernate + static SQL fragment | All related SELECTs | Alternate load paths, native SQL, cache, security policies |
| `@Filter` / `@FilterDef` | Hibernate session-scoped filter | SELECT and filter parameter binding | Forgetting to enable filter, caching, direct-load semantics |
| `@SoftDelete` / `@SQLDelete` | Hibernate version / logical-delete mechanism | UPDATE instead of DELETE, SELECT filtering | Bulk/native paths, associations, uniqueness |
| `@Subselect` + `@Immutable` | Hibernate + dialect-dependent SQL SELECT | Derived tables, refresh/read-only | Stale state, performance, projection mapping |
| `@Synchronize` | Hibernate flush synchronization | SQL before queries/subselects | Does not turn read-only entities into writable ones |
| `@JoinFormula` | Hibernate + SQL join expression | JOIN/WHERE and expression indexes | No standard relational FK, optimizer behavior |
| `@Check` / `@ColumnDefault` | Hibernate DDL metadata + DBMS | CREATE/ALTER TABLE | Schema drift from mapping, default semantics |
| `@OnDelete` | Hibernate DDL / DB cascade | FK `ON DELETE`, DELETE behavior | Diverges from ORM callbacks/caches |
| `@BatchSize` / `@Fetch(SUBSELECT)` | Hibernate fetch strategy | SELECT shape, SQL count | Query explosion or overly broad fetches |
| `@Generated` & DB-generated values | Hibernate + DB/generated columns/triggers | INSERT/UPDATE + read-back | Stale Java values, RETURNING/extra SELECT |

This table is a navigation map. These APIs can vary across Hibernate ORM 5.x, 6.x, and future releases; **read documentation for your exact project version** before adopting specific syntax.

## 5. Extension One: `@Formula`

`@Formula` maps a read property to a **SQL expression** rather than a physical column. It typically suits query-time derived values.

### 5.1. Example Computing Value from Another Column

Suppose the database stores money in cents:

```sql
create table products (
    id bigint primary key,
    price_cents bigint not null
);
```

A Hibernate entity can use:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Formula;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "price_cents", nullable = false)
    private Long priceCents;

    @Formula("price_cents / 100.0")
    private BigDecimal priceAmount;

    public Long getPriceCents() { return priceCents; }
    public BigDecimal getPriceAmount() { return priceAmount; }
}
```

When loading the entity, Hibernate can place the formula expression in SELECT:

```sql
-- Illustrative SQL; aliases and CASTs depend on dialect.
select
    p.id,
    p.price_cents,
    p.price_cents / 100.0 as formula_price
from products p
where p.id = ?;
```

`priceAmount` is a **read-only derived** mapping property; Hibernate does not treat it as an independent writable column for UPDATEs. If a plain Java getter computing `BigDecimal.valueOf(priceCents, 2)` works, you can avoid SQL dependency for this simple case.

### 5.2. Portability Points to Evaluate

- Division operators, numeric type inference, and scale differ across DBMSs.
- Some expressions need explicit `CAST`s to prevent integer division or wrong JDBC types.
- SQL functions like `date_trunc`, `regexp_replace`, or JSON functions vary by dialect.
- Formulas using correlated subqueries can incur heavy costs when loading large entity lists.
- Formulas only define how Hibernate reads values; they do not create database generated columns or indexes.
- If a formula depends on another table, verify whether it reflects fresh data when entities are cached.

### 5.3. Minimal Test Suite for `@Formula`

1. **Read value:** Insert `price_cents = 12345` via JDBC or ORM, open a fresh Session, and assert `priceAmount == 123.45`.
2. **NULL and boundaries:** Test `price_cents = NULL` if allowed by schema, negative numbers, large values, and overflow.
3. **SQL:** Capture SELECT and verify the expression renders under the target dialect without unsupported functions.
4. **Freshness:** After an UPDATE in another transaction, test behavior with a new Session, `refresh()`, and L2 cache if enabled.
5. **Performance:** For subquery formulas, measure query plans over representative datasets.

If the business only needs the value computed in Java, domain methods or DTO projections are more portable across DBMSs than `@Formula`.

## 6. Extension Two: `@ColumnTransformer`

`@ColumnTransformer` configures **SQL expressions when reading and writing a column**. It is more powerful than a Java converter because the database executes the expression.

Example storing cents while Java works in major units:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.ColumnTransformer;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_prices")
public class CatalogPrice {

    @Id
    private Long id;

    @Column(name = "amount_cents", precision = 19, scale = 0)
    @ColumnTransformer(
        read = "amount_cents / 100.0",
        write = "? * 100"
    )
    private BigDecimal amount;

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
```

This is a semantic example; the real DB column type must be compatible with the expressions. When exact casting/rounding is critical, `CAST` or DBMS-specific functions plus decimal-place constraints may be needed.

Conceptual SQL:

```sql
select amount_cents / 100.0
from catalog_prices
where id = ?;

update catalog_prices
set amount_cents = ? * 100
where id = ?;
```

Notes:

- `read` uses a SQL expression embedded into SELECT.
- `write` is a SQL expression containing bind placeholder `?`, typically requiring exactly one placeholder for the property value per annotation contract.
- Hibernate does not prove that read and write expressions are mathematical inverses for all inputs.
- After writing via an asymmetric or rounding transformation, Java state may differ from DB-stored state. Handle generated/read-back/refresh behavior accordingly.

### Risks That Must Be Tested

| Risk | Required Test |
|---|---|
| Asymmetric read/write | Persist, flush, clear, reload; compare values after reload |
| Rounding or truncation | `0.01`, `0.005`, negative numbers, high scale |
| Missing function on another DB | Run integration tests on each target DB |
| Wrong SQL binding | Capture INSERT/UPDATE + verify persisted DB value |
| Updating another property | Verify read/write expressions still preserve data accuracy |
| Null semantics | `null` and DB constraints if nullable |
| Optimistic locking | Concurrent updates if property interacts with `@Version`/dirty checking |

If conversion logic can run purely in Java, `AttributeConverter` is usually easier to port across providers. If transformations require DB capabilities like PostgreSQL encryption extensions, DBMS dependency rises sharply and separate key/secret management is required.

## 7. Extension Three: JSON and Specialized JDBC Types

Hibernate can map Java properties to database JSON types, for instance via `@JdbcTypeCode(SqlTypes.JSON)` in supported versions.

```java
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import java.util.Map;

@Entity
@Table(name = "audit_events")
public class AuditEvent {

    @Id
    private Long id;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "payload")
    private Map<String, Object> payload;

    public Map<String, Object> getPayload() {
        return payload;
    }
}
```

Hibernate selects a **JDBC type** and object/JSON serialization strategy matching the dialect and available JSON libraries. Never assume `SqlTypes.JSON` produces the exact same DDL type or bind behavior across all databases.

### 7.1. Multi-Layered JSON Portability

- PostgreSQL has `json`/`jsonb` with distinct operators and GIN indexes.
- MySQL has its own `JSON` type and expression/index syntax.
- SQL Server stores and queries JSON differently depending on version and features.
- Some systems store JSON in `CLOB`/`VARCHAR` rather than native JSON.
- Key ordering, number normalization, JSON null vs. SQL NULL handling can vary.
- Java JSON object graphs can be mutable; dirty checking and caches must understand value mutability.
- Querying by JSON paths may not be portable across HQL functions if DB-specific operators are used directly.

### 7.2. Proper Tests for JSON

**Data round-trip:**

```java
// Test idea: persist payload then open a new Session to reload.
Map<String, Object> payload = Map.of(
    "source", "mobile",
    "attempts", 2,
    "flags", List.of("verified", "paid")
);
```

Verify the reloaded payload preserves semantic data—especially numbers, nulls, booleans, nested arrays, and Unicode characters. Do not compare raw JSON text alone because DBMSs may normalize key order or numeric formatting.

**DDL test:** Verify the actual column type in the target database, not just what Hibernate requested.

**Bind/extract test:** Confirm the JDBC driver transfers values properly without unsupported casts.

**JSON query test:** If the app filters by `payload.source`, run the actual SQL/HQL on the target database and inspect indexes/execution plans.

**Migration test:** Add/rename properties in the payload and read historical rows. Historical JSON does not auto-adapt when Java classes change.

### 7.3. When Should JSON Be Replaced by a Relational Model?

JSON fits flexible payloads, sparse metadata, or fields rarely joined/filtered. If the application constantly filters and joins on fields inside JSON, needs uniqueness, foreign keys, range queries, and heavy reporting, normalized relational columns are simpler and easier to optimize.

## 8. `AttributeConverter`, `@Type`, and Custom Type SPIs

In this group, distinguish **API portability** from **data portability**.

### 8.1. `AttributeConverter` Is a Standard JPA Mechanism

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class StatusConverter
        implements AttributeConverter<PaymentStatus, String> {

    @Override
    public String convertToDatabaseColumn(PaymentStatus status) {
        return status == null ? null : status.name();
    }

    @Override
    public PaymentStatus convertToEntityAttribute(String value) {
        return value == null ? null : PaymentStatus.valueOf(value);
    }
}
```

Used on an entity:

```java
@Convert(converter = StatusConverter.class)
@Column(name = "status", length = 30)
private PaymentStatus status;
```

`AttributeConverter` is defined by Jakarta Persistence, so **API portability** is generally higher than Hibernate-specific extensions. Still, converters remain **storage data contracts**: renaming enum constants or string formats can break reading old records.

When using a converter for an enum, avoid placing conflicting enum-mapping annotations on the same property without knowing provider rules; pick one clear mapping mechanism.

### 8.2. When Are `@Type`/`UserType` Needed?

A Hibernate custom type may be needed when:

- The mapping cannot be expressed with a simple converter.
- Deep control over JDBC type/binding/extraction is needed.
- Custom mutability plans, equality, hashing, or caching are required.
- Using a database-specific type lacking standard support.
- Specialized domain structures must be mapped.

However, SPIs like `UserType`, `JavaType`, `JdbcType`, and type-registration annotations can change across major Hibernate releases. Code written for ORM 5.x does not necessarily drop cleanly into ORM 6.x/7.x.

### 8.3. Extra Tests for Custom Types

- **Null:** Java null ↔ SQL NULL obeys the contract.
- **Round-trip:** Boundary values, Unicode, binary, large payloads.
- **Equality:** Dirty checking neither triggers false updates nor misses real edits.
- **Mutability:** In-memory mutation of mutable value objects/collections is detected properly.
- **Caching:** Deep copy/disassemble/assemble works across L2 cache.
- **Bulk/native paths:** Data written via plain JDBC reads back cleanly through this type.
- **Schema:** JDBC type matches target DB column type.
- **Upgrade:** Compile and run integration tests on every major Hibernate upgrade.

A simple JPA converter can be code-portable while still causing painful **data migrations** if its stored representation is already widespread.

## 9. Static SQL Filtering with `@SQLRestriction`

In Hibernate ORM versions supporting it, `@SQLRestriction` applies a **static SQL predicate** when loading entities or collections within the annotation's scope.

Example of a record with a logical-delete flag:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "documents")
@SQLRestriction("deleted = false")
public class Document {

    @Id
    private Long id;

    @Column(nullable = false)
    private boolean deleted;

    @Column(nullable = false)
    private String title;
}
```

`deleted = false` is a **SQL fragment**, not an arbitrarily parameterizable HQL predicate. Hibernate inserts this predicate when loading `Document` through supported ORM paths.

### Portability Risks

- DBMSs vary in boolean representation (`false`, `0`, bit types).
- The SQL fragment uses **database column names**, not necessarily Java field names.
- Interaction with aliases, JOINs, collections, ID loaders, and inheritance must be tested per Hibernate version.
- Native SQL or plain JDBC bypasses Hibernate conditions automatically.
- Static filters cannot vary by user, tenant, or runtime context.
- Never treat this predicate as a **security boundary**, as non-ORM read/write paths still exist.

### Recommended Tests

1. Insert both `deleted=false` and `deleted=true` rows via JDBC.
2. Run HQL querying the entity and confirm only expected rows return.
3. Verify loading by ID and associations targeting the entity in your mapping/version.
4. Confirm native SQL sees both rows so security limits are clear.
5. Capture SQL and verify the predicate actually appears in key queries.
6. Measure query plans; low-selectivity predicates may need composite indexes.

If your Hibernate version supports native `@SoftDelete`, consider it over assembling separate annotations/filters manually for logical deletion.

## 10. Parameterized Filters: `@FilterDef` and `@Filter`

`@Filter` handles SQL conditions whose parameters vary per Session or unit of work, e.g. restricting documents by region.

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;

@Entity
@Table(name = "documents")
@FilterDef(
    name = "regionFilter",
    parameters = @ParamDef(
        name = "region",
        type = String.class
    )
)
@Filter(
    name = "regionFilter",
    condition = "region_code = :region"
)
public class Document {

    @Id
    private Long id;

    @Column(name = "region_code", nullable = false)
    private String regionCode;
}
```

When querying:

```java
try (Session session = sessionFactory.openSession()) {
    session.enableFilter("regionFilter")
        .setParameter("region", "HCM");

    List<Document> documents =
        session.createSelectionQuery(
            "from Document", Document.class
        ).getResultList();
}
```

HQL does not mention `regionCode`, yet Hibernate injects the filter into SQL according to mapping scope.

### Why Dynamic Filters Need Careful Testing

- The filter must be **enabled** and parameterized on every relevant Session/context.
- Do not assume loading by identifier, all associations, and cache hits apply filters identically; behavior depends on loader type and mapping.
- Filter parameters affect cache correctness. Know how caching interacts with enabled filters.
- When Sessions are framework-managed, ensure filters never "leak" into another unit of work; never share Sessions across threads.
- Native SQL does not automatically apply Hibernate filters.
- When using filters for tenant isolation, **never rely on them as the sole authorization mechanism**.

### Filter Test Matrix

| Scenario | What to Verify |
|---|---|
| Filter disabled | Does the query return cross-region data per contract? |
| Filter enabled with HCM | Only HCM records appear in filtered queries |
| Filter enabled with HN | Cached HCM results are never mistakenly reused |
| Load by ID | Exact behavior of your Hibernate loader |
| Accessing lazy association | Does the association-load query apply the filter? |
| Native SQL | Filter absent by default; service must enforce guards |
| Concurrent requests | Parameters/sessions stay isolated with no cross-leakage |

Filters promote SQL condition reuse in mappings, yet for security-critical boundaries add authorization checks and data isolation at appropriate layers—even database row-level security where warranted.

## 11. Soft Delete: `@SoftDelete` and `@SQLDelete` Approaches

**Soft delete** expresses deletion as a state update such as `deleted=true` instead of immediate physical removal.

### 11.1. Native Soft-Delete Mapping

In modern Hibernate ORM versions supporting `@SoftDelete`, you can write:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@Table(name = "articles")
@SoftDelete(
    strategy = SoftDeleteType.DELETED,
    columnName = "deleted"
)
public class Article {

    @Id
    private Long id;

    @Column(nullable = false)
    private String title;
}
```

This example uses `SoftDeleteType.DELETED`, meaning the indicator column tracks "is deleted." Verify **Hibernate version**, indicator type, converters, and DDL against documentation for your exact release. You cannot move this annotation to another JPA provider expecting it to work.

### 11.2. Older Custom Approach

Projects may encounter:

```java
@SQLDelete(sql =
    "update articles set deleted = true where id = ?")
@SQLRestriction("deleted = false")
@Entity
@Table(name = "articles")
class Article {
    // Mapping and SQL depend on version, placeholder count,
    // version column, and stored procedure semantics.
}
```

`@SQLDelete` supplies custom deletion SQL. **The SQL above is schematic only**: when entities use `@Version`, SQL parameter order and expectation checks may need adaptation. Hardcoded SQL ignoring version can break optimistic locking or mismatch the real mapping.

### What Must Be Tested for Soft Delete

- `remove(entity)` executes an UPDATE/indicator change instead of physical DELETE.
- Normal queries exclude deleted entities.
- Load by ID and lazy associations behave as expected.
- `@OneToMany`/collection filtering behaves properly.
- Does HQL bulk `delete from Article` follow the same semantics or bypass hooks? Verify per version and query path.
- Direct native SQL/JDBC deletes bypass soft-delete policies.
- How do unique constraints behave when "deleting and recreating the same business key"?
- Are `@Version` and concurrent deletes verified properly?
- Do caches/invalidations and reports account for deleted records as intended?

Specifically, because soft-deleted rows remain in the table, `UNIQUE(email)` keeps claiming the old email. Reusing business keys after soft delete may require partial unique indexes or state-aware uniqueness; syntax and semantics vary by DBMS.

## 12. `@Subselect` and `@Immutable`: Read-Only Entities from Logical SQL Views

Sometimes an aggregated read model across tables fits mapping as a read-only entity. Hibernate supports `@Subselect` with a custom SELECT query, typically combined with `@Immutable`.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.annotations.Immutable;
import org.hibernate.annotations.Subselect;
import org.hibernate.annotations.Synchronize;
import java.math.BigDecimal;

@Entity
@Immutable
@Subselect("""
    select
        c.id as customer_id,
        count(o.id) as order_count,
        coalesce(sum(o.total_amount), 0) as total_spent
    from customers c
    left join orders o on o.customer_id = c.id
    group by c.id
    """)
@Synchronize({"customers", "orders"})
public class CustomerSpending {

    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "order_count")
    private Long orderCount;

    @Column(name = "total_spent")
    private BigDecimal totalSpent;

    protected CustomerSpending() {}

    public Long getCustomerId() { return customerId; }
    public Long getOrderCount() { return orderCount; }
    public BigDecimal getTotalSpent() { return totalSpent; }
}
```

This is illustrative SQL; check return types of `COUNT`, `SUM`, `COALESCE`, and matching aliases on the target database.

**`@Subselect` does not create a database `VIEW`**. It declares the SQL expression Hibernate reads from. `@Immutable` signals the entity is not managed for updates like writable entities; writes go through source tables or separate mechanisms.

`@Synchronize` lists involved tables so Hibernate coordinates **flush synchronization** before certain queries per mapping. It does not guarantee freshness in all cases, does not automatically invalidate caches when external SQL writes directly, and does not make `@Subselect` updatable.

### Necessary Tests

1. Create customers and orders via SQL/ORM.
2. Query `CustomerSpending` and verify counts and sums.
3. Mutate `orders` in a transaction and verify pre-/post-flush behavior per contract.
4. Open a fresh Session to avoid false passes from the first-level cache.
5. Test customers with zero orders: `count = 0`, `totalSpent = 0`.
6. Test orders with NULLs if allowed, rounding, and overflow.
7. Inspect actual SQL/`EXPLAIN` to assess aggregate and join costs.
8. Never assume updating an `@Immutable` entity writes back to source tables.

If the subselect SQL is complex and shared across applications, a migration-managed **database VIEW** or DTO query may be easier to govern; weigh VIEW portability on target DBMSs.

## 13. `@JoinFormula` and Non-Standard Joins

Hibernate can map an association via a **SQL expression** instead of a standard foreign key column.

Example matching an object via a transformed code:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.JoinFormula;

@Entity
@Table(name = "orders")
class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinFormula(
        value = "upper(customer_code)",
        referencedColumnName = "normalized_code"
    )
    private Customer customer;
}
```

This example **depends on schema and DBMS**: `customers` must have `normalized_code` with proper uniqueness semantics, and `upper` must behave consistently under data collations. Rendered SQL/join syntax may vary across Hibernate versions. Do not adopt this without testing.

### What Must Be Verified

- Hibernate renders the JOIN/ON expression with accurate aliases, columns, and functions.
- Queries resolve exactly one `Customer` when mapping to a natural/business key.
- Nulls and case-insensitive comparisons behave cleanly.
- Collation/Unicode behavior stays consistent.
- Expression/generated-column indexes prevent large scans.
- Database referential integrity: formula joins **do not equal FK constraints**.
- Changing referenced codes does not silently point links to different entities.
- Real SQL on every supported DBMS.

If joining via a single stable key, `@JoinColumn` + real FK is far more portable and reliable than `@JoinFormula`.

## 14. `@Check` and `@ColumnDefault`: DDL Metadata, Not Java Validation

Some Hibernate extensions primarily influence DDL:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Check;
import org.hibernate.annotations.ColumnDefault;

@Entity
@Table(name = "inventory_items")
@Check(constraints = "quantity >= 0")
class InventoryItem {

    @Id
    private Long id;

    @Column(nullable = false)
    private int quantity;

    @ColumnDefault("'ACTIVE'")
    @Column(length = 20)
    private String status;
}
```

- `@Check` can emit a `CHECK` constraint during Hibernate schema generation.
- `@ColumnDefault` describes a DB column default during Hibernate DDL generation.
- Neither invokes Jakarta Bean Validation on Java objects.
- If production disables Hibernate DDL generation, those constraints/defaults **will not appear automatically** in the database.

Intended schema SQL:

```sql
alter table inventory_items
add constraint chk_quantity_nonnegative
check (quantity >= 0);
```

### What Needs Testing

- Does the DB catalog actually contain the constraint after migrations?
- Does plain JDBC inserting `quantity=-1` get rejected by the DB?
- Does an ORM insert omitting `status` trigger the DB default? Hibernate might explicitly send `NULL`, bypassing the default.
- If using `@DynamicInsert` to omit null columns from INSERT, what SQL is emitted and when is the Java value read back?
- Are DDL syntax, CHECK expressions, and default functions portable to other DBMSs?
- Do violating legacy rows block migrations?

**`@ColumnDefault` does not initialize Java fields.** If a domain default is needed, initialize it in Java constructors/fields; if a DB-generated default is needed, configure how Hibernate reads back post-INSERT values.

## 15. `@OnDelete` and Database Cascades

`@OnDelete` declares cascade behavior on a **database constraint**, for example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;

@Entity
class OrderLine {

    @Id
    private Long id;

    @ManyToOne(optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    @OnDelete(action = OnDeleteAction.CASCADE)
    private PurchaseOrder order;
}
```

When schema generation matches expectations, `order_lines.order_id` receives `ON DELETE CASCADE`. Contrast this with:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
```

`CascadeType.REMOVE` is **ORM lifecycle cascade**; `ON DELETE CASCADE` is **database-side delete propagation**.

| Question | ORM Cascade Remove | Database ON DELETE CASCADE |
|---|---|---|
| Who deletes children? | Hibernate coordinates entity actions | DBMS |
| Applies to direct SQL parent delete? | No | Yes, if the physical FK has ON DELETE |
| Do child Java lifecycle callbacks run? | Can run per ORM operation | Not triggered by the DB |
| Is L2 cache automatically fully consistent? | Depends on ORM invalidation | Must account for DB-side deletes |
| Is SQL DDL portable? | Java ORM mapping is fairly standard | Syntax/actions depend on DBMS |

### Minimal Tests

1. Inspect real DDL to confirm the FK carries `ON DELETE CASCADE`.
2. Create an order with multiple lines.
3. Delete parent via ORM and confirm child DB rows vanished.
4. Delete parent via direct JDBC in a test transaction and verify DB cascade.
5. Check Session/L2 cache state for associations under DB-side deletion.
6. Confirm callbacks/auditing still run as business rules demand.

Do not replace ORM cascades with DB cascades if domain auditing requires callbacks before each child deletion, unless an alternate auditing mechanism is designed.

## 16. `@BatchSize` and `@Fetch(SUBSELECT)`: Performance-SQL Portability

Some extensions do not alter stored data, yet alter **association-fetching strategies**. They typically carry Hibernate API dependency with substantial SQL impact.

### 16.1. `@BatchSize`

```java
import jakarta.persistence.*;
import org.hibernate.annotations.BatchSize;

@Entity
class Department {

    @Id
    private Long id;

    @OneToMany(mappedBy = "department")
    @BatchSize(size = 32)
    private List<Employee> employees;
}
```

When multiple lazy collections initialize, Hibernate can batch multiple keys into queries to curb N+1. Generated SQL typically uses `IN (?, ?, ...)` predicates or a dialect/loader-appropriate form.

What to test:

- With 50 departments, how many actual queries run when accessing collections?
- Does SQL exceed target dialect `IN`-parameter limits?
- Does batch size 32 fit data volume, heap usage, and round-trips?
- How does it interact with first-level cache, L2 cache, and pagination?
- Does it fetch unneeded associations, inflating payload size?

### 16.2. `@Fetch(FetchMode.SUBSELECT)`

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@Entity
class Department {

    @Id
    private Long id;

    @OneToMany(mappedBy = "department")
    @Fetch(FetchMode.SUBSELECT)
    private List<Employee> employees;
}
```

In certain cases, Hibernate can load multiple collections with a subselect derived from the prior parent query. SQL shape differs from batch `IN` and depends on Session/query state.

Risks:

- The subselect may match more parents than the UI actually needs.
- Complex queries or pagination can make the subselect costly.
- Dialect differences in subqueries, execution plans, and row estimates.
- Never assume "one SELECT" is always faster than "a few SELECTs."

These are two **measurement-driven optimizations**. When code is already functionally right, they can help without creating proprietary DBMS business semantics—though SQL shape may still shift across Hibernate upgrades.

## 17. `@Generated` and Database-Generated Values

Many systems have columns populated by triggers, computed columns, or DB defaults. Hibernate can be informed that a value is DB-generated so it reads it back after INSERT/UPDATE.

Conceptual example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Generated;
import org.hibernate.generator.EventType;

@Entity
@Table(name = "orders")
class Order {

    @Id
    private Long id;

    @Generated(event = {EventType.INSERT, EventType.UPDATE})
    @Column(name = "audit_token")
    private String auditToken;
}
```

This is a conceptual mapping requiring the database to **actually have triggers/computed logic** filling `audit_token` on those events. Annotation settings, property writability, triggers, and SQL returning/follow-up selects must be configured for your exact Hibernate version.

### Easily Overlooked Points

- `@Generated` does not create database triggers automatically.
- Hibernate must know when to read back DB-generated values.
- DBMSs differ on `RETURNING`/`OUTPUT` support, altering SQL statement counts.
- If managed Java values go stale after native SQL/bulk updates, refresh or open a new persistence context.
- Generated values can change outside Java setters, affecting equality, auditing, and caches.
- DB defaults may not trigger when INSERT passes explicit `NULL`.

Tests should cover INSERT, UPDATE, fresh-Session reload, direct JDBC updates, rollbacks, concurrency, and post-flush/post-commit value checks.

## 18. Distinguishing Functional Tests, SQL Tests, and Schema Tests

A mapping can pass functional tests while still emitting bad SQL or relying on an incomplete schema.

### Layer A — Entity Semantics Tests

Examples:

- Persist → flush → clear → reload.
- Reading and updating complex fields.
- Nulls, Unicode, numeric boundaries, and timezones.
- Lazy associations across Session open/close.
- Concurrent transactions and unique/locking behavior.
- Cache enabled/disabled and out-of-ORM modifications.

This layer answers: **Are business outcomes right?**

### Layer B — Executed SQL Tests

Observe:

- Which expressions appear in generated SQL?
- Are there unexpected SELECT/INSERT/UPDATE/DELETE statements?
- Are there SQL functions or casts valid only on one DBMS?
- How many JDBC statements execute?
- Do queries bind parameters instead of concatenating input?
- Do bulk updates and native SQL bypass expected entity hooks?
- Do soft-delete/filter WHERE predicates appear on tested query paths?

This layer answers: **What SQL is Hibernate actually sending?**

### Layer C — Schema Tests

Observe:

- Does the database have right column types and complete constraints?
- Do Unique/FK/CHECK/default/trigger/index objects exist?
- Do migrations succeed on both empty databases and legacy-populated databases?
- Does Hibernate schema validation detect supported mismatches?
- Can direct non-ORM SQL break invariants?

This layer answers: **Is the real database properly built to support the mapping?**

### Layer D — Execution Plan and Operations Tests

Observe:

- Does SQL use appropriate indexes?
- Are there full table scans, heavy sorts, or join explosions?
- How many rows/bytes are read and transferred over JDBC?
- Lock waits, transaction duration, and connection pool usage.
- P95/P99 latency on representative datasets.
- Scaling impact as tenants or subtypes grow.

This layer answers: **Does the mapping run cleanly on real data?**

No single layer replaces the others.

## 19. Why Test Against a Real DBMS Instead of Only H2?

H2 is helpful for lightweight unit and integration tests, yet **H2 compatibility mode does not turn it into real PostgreSQL, Oracle, or MySQL**.

Differences can include:

- DDL types and handling of `BOOLEAN`, `JSON`, `UUID`, `ARRAY`.
- Functions like `date_trunc` and JSON paths.
- Identifier normalization and quoted names.
- String comparison, collation, and Unicode.
- Timezone and timestamp precision.
- `RETURNING`, sequences, identity generation.
- `CHECK`, deferred constraints, partial indexes.
- Query optimizers, execution plans, and lock/isolation semantics.
- JDBC driver binding for specialized types.

A `@Formula` passing on H2 does not prove it runs on production databases. Conversely, a valid PostgreSQL native function may fail on H2 even though production mappings are completely sound.

### Testcontainers and Real Databases

A practical strategy uses Testcontainers to run the target DBMS in integration tests, e.g. PostgreSQL:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class MappingIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void databaseIsAvailable() {
        // Initialize SessionFactory/DataSource using:
        // postgres.getJdbcUrl()
        // postgres.getUsername()
        // postgres.getPassword()
        //
        // Run real migrations, then execute mapping tests.
    }
}
```

This is a skeleton, not a complete Hibernate bootstrap application. In Spring Boot, use `@DynamicPropertySource` or test integration configuration to wire JDBC URL/username/password from the container.

**Pin image versions deliberately** to match your operating DBMS version; avoid testing on `latest` and assuming it mirrors production. If supporting multiple DBMSs, run a CI matrix across every committed engine/version, at least on scheduled runs and before major releases.

## 20. Round-Trip Integration Test Example with Hibernate

A meaningful test must create data, write to a real DB, clear the persistence context so it does not receive an object from the first-level cache, and reload.

```java
@Test
void formulaShouldReadDatabaseCalculatedValue() {
    Long productId = 101L;

    // Assumes test setup ran migrations and seeded data:
    // INSERT INTO products(id, price_cents) VALUES (101, 12345)

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        Product product = session.find(Product.class, productId);

        assertNotNull(product);
        assertEquals(
            0,
            new BigDecimal("123.45")
                .compareTo(product.getPriceAmount())
        );

        tx.commit();
    }
}
```

This conceptual JUnit test assumes `Product` carries the `@Formula` mapping shown earlier. In real tests, seed data via JDBC in a separate transaction and clean up via rollback or database resets.

**Why is `session.clear()` or a fresh Session necessary?** If you `persist` an entity and immediately read it back in the same Session, Hibernate can return the original managed object without executing a SELECT. Such a test **proves nothing** about SQL read expressions or JDBC extraction.

### Full Lifecycle Test

```text
Prepare schema via real migrations
        ↓
Insert canonical data via JDBC or ORM
        ↓
Flush + commit
        ↓
Close Session / open fresh Session
        ↓
Reload and assert values
        ↓
Update or run bulk/native operations
        ↓
Flush + commit
        ↓
Open fresh Session and re-verify
        ↓
Inspect SQL logs / statement capture / schema
```

For soft deletes and filters, test HQL, `find`, associations, and native SQL paths to verify extension boundaries.

## 21. Capturing SQL with `StatementInspector`

Hibernate provides `org.hibernate.resource.jdbc.spi.StatementInspector` to inspect or modify SQL before a JDBC statement is prepared.

An inspector that simply records SQL:

```java
import java.util.ArrayList;
import java.util.List;
import org.hibernate.resource.jdbc.spi.StatementInspector;

public final class SqlCapture implements StatementInspector {

    private final List<String> statements = new ArrayList<>();

    @Override
    public String inspect(String sql) {
        statements.add(sql);
        return null; // null: keep SQL unchanged; do not rewrite statement.
    }

    public List<String> statements() {
        return List.copyOf(statements);
    }
}
```

Attach an isolated inspector when opening a Session using supported Hibernate APIs:

```java
SqlCapture capture = new SqlCapture();

try (Session session = sessionFactory
        .withOptions()
        .statementInspector(capture)
        .openSession()) {

    Transaction tx = session.beginTransaction();

    List<Document> documents = session
        .createSelectionQuery(
            "from Document", Document.class
        )
        .getResultList();

    tx.commit();
}

for (String sql : capture.statements()) {
    System.out.println(sql);
}
```

`SqlCapture` using `ArrayList` fits only when the inspector belongs to **a single sequentially used Session** as shown. If registered globally on `SessionFactory` across concurrent threads, use thread-safe collections and trace isolation.

### What `StatementInspector` Sees and Does Not See

- Sees SQL text prepared by Hibernate through the inspector hook.
- Does not include **bound parameter values**; placeholders usually remain `?`.
- Does not report execution plans, JDBC timings, or actual row counts.
- Does not see SQL run on JDBC connections outside Hibernate.
- SQL text aliases and formatting may change on Hibernate upgrades even when semantics stay identical.

Use the inspector to assert statement counts and key SQL characteristics, pairing with bind logs or a JDBC proxy when needed. Never assert against generated aliases like `p1_0` or exact whitespace, as those are **implementation details**, not stable contracts.

## 22. How to Assert SQL Without Brittle Tests

A common mistake is writing tests requiring exact SQL string matches:

```java
assertEquals(
    "select p1_0.id,p1_0.price_cents from products p1_0 where p1_0.id=?",
    sql
);
```

When upgrading Hibernate, aliases, column order, or whitespace can shift while data and performance remain fine. Such tests create **false regressions**.

Instead, separate three kinds of assertions:

### 22.1. Result Assertions (Mandatory)

```java
assertEquals(expectedAmount, actualAmount);
```

If mapping semantics are wrong, tests must fail even if the SQL looks plausible.

### 22.2. SQL Property Assertions (When Justified)

For example:

- `@Formula`: SQL SELECT includes the required derived expression.
- `@SQLRestriction`: document-reading queries include the restricting predicate.
- `@ColumnTransformer`: UPDATE contains the expected write transformation.
- `@BatchSize`: SELECT count avoids N+1 on representative workloads.
- `@OnDelete`: database FK has `ON DELETE CASCADE` (asserted via catalog/DDL).

Normalize whitespace, lowercase SQL keywords, or match predicates without depending on aliases. **Never check a single keyword and treat it as complete proof**; combine with data assertions and SQL counts.

### 22.3. Golden SQL Snapshots Only When Truly Needed

Some projects tightly govern SQL due to critical query plans and audits. Snapshots can be maintained per Hibernate version/dialect, explicitly treated as **implementation-compatibility tests** expected to be updated on upgrades. Never rely on snapshots as the sole proof of correctness.

## 23. Counting SQL Statements and Checking for N+1

Extensions like `@BatchSize` or `@Fetch(SUBSELECT)` are often chosen to reduce SELECT counts.

Suppose we load 40 departments and access employees:

```java
SqlCapture capture = new SqlCapture();

try (Session session = sessionFactory
        .withOptions()
        .statementInspector(capture)
        .openSession()) {

    Transaction tx = session.beginTransaction();

    List<Department> departments =
        session.createSelectionQuery(
            "from Department", Department.class
        ).getResultList();

    for (Department dept : departments) {
        dept.getEmployees().size();
    }

    tx.commit();
}

long selectCount = capture.statements().stream()
    .map(String::stripLeading)
    .filter(sql -> sql.regionMatches(
        true, 0, "select", 0, 6
    ))
    .count();
```

This snippet counts statements starting with `select`; for SQL using CTEs starting with `with`, query comments, or other statements, use a fuller SQL classifier. Do not rely on a naive counter to classify every statement.

To avoid false positives:

- Seed representative counts of departments and employees.
- Open a fresh Session so first-level cache does not hide queries.
- Control second-level cache on/off state.
- Compare query counts under identical workloads before and after changes.
- Ensure the loop **actually initializes** collections.
- Measure latency and transferred bytes, not just SQL counts.

**Fewer SELECTs does not automatically mean faster** if a combined query returns far more rows or causes expensive sorts/hash joins.

## 24. Schema Tests and Migration Verification

DDL-related extensions like `@Check`, `@ColumnDefault`, `@OnDelete`, or JSON types must be verified against the **real schema**, not just source annotations.

Useful workflow:

1. Spin up an empty database of the exact DBMS/version.
2. Apply all migrations identically to production.
3. Bootstrap Hibernate with appropriate schema validation.
4. Query database catalog metadata to verify constraints, indexes, and types.
5. Execute plain JDBC intentionally violating each enforced constraint.
6. Confirm the database rejects it as expected.
7. Test upgrade migrations against snapshots of older schemas/data.
8. Test rollback/forward-fix paths for changes that are hard to reverse.

For example, if `@Check` requires `quantity >= 0`, testing only:

```java
item.setQuantity(-1);
assertThrows(..., () -> session.flush());
```

is insufficient if Hibernate or Bean Validation intercepts it before SQL reaches the DB. To prove **real DB constraints**, use direct JDBC to insert/update negative values inside a test transaction and assert the database SQL exception.

### Hibernate `validate` Does Not Audit All DDL

`hibernate.hbm2ddl.auto=validate` catches certain schema mismatches like tables, columns, and types, yet should not be treated as a comprehensive auditor for every `UNIQUE`, `CHECK`, default, index, trigger, and FK action across all dialects.

Pragmatic rule: migrations govern schemas, while schema validation serves as **an extra drift-detection layer**.

## 25. Multi-DBMS Compatibility Testing

If an application commits to supporting PostgreSQL, MySQL, and SQL Server, SQL-dependent extensions must be tested against all three. Structure tests like:

```text
                  Mapping integration tests
                             |
              +--------------+--------------+
              |              |              |
         PostgreSQL        MySQL        SQL Server
         supported v.    supported v.    supported v.
              |              |              |
        Real driver     Real driver     Real driver
              |              |              |
          Migrations      Migrations      Migrations
              |              |              |
        Assertions       Assertions       Assertions
```

For each DBMS, verify:

- DDL/migrations apply cleanly.
- CRUD and round-trip behavior for each extension.
- Related HQL/Criteria queries.
- Native SQL intentionally using dialect-specific functions/types.
- Negative constraint tests.
- SQL counts and query plans for critical use cases.
- Post-migration data fidelity, including timezones and precision.
- Behavior with caching enabled and during invalidations.

### SQL Does Not Have to Be Identical Across Dialects

The Dialect's purpose is generating SQL **suited to each DBMS**. Cross-database tests should therefore not demand identical SQL text from PostgreSQL and SQL Server. Verify instead:

1. **Identical business outcomes and invariants**.
2. **Valid SQL** on each dialect.
3. **Performance contracts** met against each DBMS's baseline.
4. Differences documented where Hibernate cannot hide them.

If a feature requires a vendor operator unsupported on one DB, select alternate mappings per profile/persistence unit, dialect-specific queries, or explicitly declare support boundaries. Never "fake portability" by silently disabling tests.

## 26. Testing Hibernate ORM Version Upgrades

An extension may run smoothly on the same DBMS yet break or change behavior during a Hibernate upgrade:

- Legacy annotations replaced or moved/redefined.
- Custom type SPI methods and contracts changed.
- SQL AST translator emitting different JOIN/UNION structures.
- Changes in how filters/restrictions apply to associations.
- Differences in lazy loading, bytecode enhancement, and batch fetching.
- Additions/changes in bulk DML or soft-delete handling.
- Improved JDBC binding/DDL type mappings changing emitted SQL.
- Changes in how natural-ID/entity/query caches interact with extensions.

For controlled upgrades:

**Before upgrading:** Document Hibernate version, dialect, JDBC driver, DBMS version, inventory of Hibernate-specific annotations, and key SQL tests.

**During upgrading:** Compile, run migrations/bootstrap, execute real-DB integration tests, and compare query results, query counts, and sensitive query plans.

**After upgrading:** Verify exception behavior, batch operations, second-level cache, lifecycle callbacks, generated values, and custom SQL fragments.

**On failure:** Isolate whether the failure lies in API, SQL generation, JDBC binding, database semantics, or cache. Never patch over it with another `@Formula` without understanding root cause.

Major upgrades always warrant reading the target version's migration guide. **Passing tests are runtime evidence**, not a blanket guarantee for unexercised code branches.

## 27. Testing Data Writes Outside Hibernate

Extensions may take effect only during Hibernate-managed entity operations.

For example:

- `@SQLRestriction` does not inject WHERE predicates into plain JDBC.
- `@Filter` does not apply to another service's SQL.
- `@Formula` does not update the database; it only computes on Hibernate reads.
- `@ColumnTransformer` does not run when a SQL script updates the column directly.
- `@SoftDelete` does not intercept external `DELETE` statements.
- `@Generated` does not make the DB generate values without real triggers/defaults.
- Hibernate custom types do not control how external clients encode data.
- `@BatchSize` is irrelevant to raw JDBC.

Thus, when a database has multiple writers, decide **which invariants must live inside the DB schema**: unique constraints, foreign keys, check constraints, triggers, or row-level policies. Java mappings only govern paths flowing through Hibernate under their contracts.

### An Important Integration Scenario

1. Load an entity with Hibernate into the persistence context.
2. Update the row via separate coordinated JDBC or another transaction.
3. Access the managed entity in the old Session.
4. Observe stale state, refresh behavior, and caches.
5. Open a new Session and verify actual DB state.

Never misinterpret stale objects as Hibernate "ignoring" database updates; the persistence context has an identity map and does not re-query fields on every getter call.

## 28. Security Risks When Writing SQL Fragments in Annotations

Extensions containing raw SQL use compile-time string literals written by developers. That differs fundamentally from **concatenating untrusted user input** into SQL.

Never build dynamic SQL metadata from untrusted input:

```java
// Do NOT do this in runtime SQL:
String sql = "select * from orders where code = '" + input + "'";
```

In runtime queries, bind parameters:

```java
Order order = session.createSelectionQuery("""
    from Order o where o.code = :code
    """, Order.class)
    .setParameter("code", input)
    .uniqueResult();
```

`@Filter` likewise uses parameters bound by Hibernate safely; never interpolate user values directly into SQL condition strings.

### Risks Beyond SQL Injection

- **Tenant isolation:** Forgetting to enable a filter or using native SQL bypassing policy can leak cross-tenant data.
- **PII:** SQL bind logging can expose emails, ID numbers, and tokens.
- **Encryption functions:** DB-specific encryption requires secure key management, rotation, and DB permissions.
- **Privileged function execution:** Proprietary functions/stored procedures may carry side effects or elevated privileges.
- **Soft deletes:** "Deleted" data remains on disk and in backups unless retention/purge policies exist.

Never treat Hibernate annotations as the sole security layer. Enforce authorization, transaction isolation, and DB permissions properly.

## 29. End-to-End Evaluation Example: Choosing JSON and Formula for a Catalog

Suppose a catalog service needs to:

- Store extensible product attributes: color, size, tags.
- Display price in major currency units while the DB stores cents.
- Show only unhidden products.
- Optimize loading 50 products on a listing page.

A proposal using three extensions:

```java
@Entity
@Table(name = "catalog_products")
@SQLRestriction("hidden = false")
public class CatalogProduct {

    @Id
    private Long id;

    @Column(name = "price_cents", nullable = false)
    private Long priceCents;

    @Formula("price_cents / 100.0")
    private BigDecimal price;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "attributes")
    private Map<String, Object> attributes;

    @Column(name = "hidden", nullable = false)
    private boolean hidden;
}
```

Evaluating the three extensions:

### 29.1. `@SQLRestriction("hidden = false")`

**Benefit:** Avoids repeating visibility predicates across many HQL entity queries.

**Limits:** Native SQL/JDBC are unprotected; loader and cache behavior must be verified. If admins must inspect hidden products, an always-restricted entity mapping is inconvenient.

**Tests:** Seed both hidden and visible rows, test listing queries and ID lookups, inspect SQL + results. Test separate admin access paths.

**Alternative:** Predicates in repositories/specifications, database views, or role/use-case-scoped parameterized filters.

### 29.2. `@Formula("price_cents / 100.0")`

**Benefit:** Provides a readable property in ORM queries.

**Limits:** SQL numeric semantics vary across DBs; precision needs care, and the formula may recompute repeatedly on listings.

**Tests:** Test 0, 1 cent, 12345 cents, negative values if allowed, very large values; verify exact monetary representation in a fresh Session.

**Alternative:** Java getter with `BigDecimal.valueOf(priceCents, 2)`, avoiding SQL formulas unless filtering/sorting by the expression in the DB.

### 29.3. `@JdbcTypeCode(SqlTypes.JSON)`

**Benefit:** Flexible attributes, fewer auxiliary tables for rarely joined metadata.

**Limits:** DB JSON column types and query functions differ. Mutability and dirty checking of `Map` must be understood.

**Tests:** Round-trip nested objects, Unicode, numbers, nulls; query by JSON key if used; measure indexes/query plans.

**Alternative:** JPA `AttributeConverter` storing JSON as text, or separate relational tables if constraints/joins are required.

### 29.4. Decision Summary Table

| Extension | Keep It? | Conditions |
|---|---|---|
| `@SQLRestriction` | Consider | All common read paths must be tested; do not use for authorization |
| `@Formula` | Not necessarily | A Java getter may suffice and stay more portable |
| JSON mapping | Can be useful | Target DB supports it, JSON tests pass, migration plan is clear |
| Index on hidden/price | Measure | Choose based on query plans and real data |

This lesson does not mandate always picking the solution with the fewest extensions. It requires **explainable benefits and test-covered risks**.

## 30. Pre-Merge Extension Review Checklist Template

A checklist for code reviews or ADRs (Architecture Decision Records):

| Category | Review Question | Evidence Expected |
|---|---|---|
| Business | Why isn't standard JPA enough? | Clear use case |
| Provider | Which Hibernate version owns the annotation? | API/version in build |
| Dialect | Any custom raw SQL functions/types? | Real SQL on target DB |
| Schema | Do constraints/indexes/types/triggers exist? | Migrations and DB catalog |
| Semantics | Are nulls, timezones, decimals, Unicode accurate? | Round-trip + boundary tests |
| Read | Do ID/HQL/association queries work? | Integration tests |
| Write | Do INSERT/UPDATE/DELETE/bulk/native work? | Integration tests |
| Cache | Can L1/L2/query cache cause staleness? | Tests with cache on/off |
| Concurrency | How are races/locking/uniqueness handled? | Transactional tests |
| Performance | Are query counts, plans, and latencies acceptable? | SQL count/EXPLAIN/baseline |
| Upgrade | Any Hibernate major-upgrade risks? | Compatibility matrix |
| Fallback | What changes if DB/provider switches? | Alternative/migration plan |

Not every feature requires a long document. However, when an extension touches critical data, security, or high-traffic queries, provide concrete evidence rather than "it worked on my machine."

## 31. Typical Misconceptions

### "Using a Hibernate Dialect makes every SQL fragment automatically portable."

False. Dialects handle differences when Hibernate **generates SQL itself**, whereas fragments in `@Formula`, `@ColumnTransformer`, or `@JoinFormula` can still use DBMS-specific functions or operators. Dialects do not rewrite arbitrary custom SQL into equivalent syntax.

### "Unit tests mocking `Session` are enough to verify annotations."

False. Mocks only check API call flows; they never execute parsers, SQL translation, JDBC binding, or DB constraints. SQL-dependent extensions require integration tests against Hibernate and a real DBMS.

### "H2 PostgreSQL compatibility mode eliminates the need for PostgreSQL tests."

False. Compatibility modes do not replicate all types, JSON functions, collations, transactions, optimizers, and constraint semantics.

### "Persisting and calling `find` in the same Session proves the converter works."

Uncertain. First-level cache can return the newly persisted object without reading JDBC values back. Flush/commit and open a new Session or clear the context to test round-trips.

### "Tests only need to compare full SQL strings."

Unsuitable in most cases. Aliases and formatting can change across Hibernate versions while semantics remain accurate. Prioritize data assertions, key SQL properties, and statement counts where relevant.

### "Testing only SELECT is sufficient."

Insufficient. `@ColumnTransformer` affects INSERT/UPDATE, `@SoftDelete` affects DELETE, `@Generated` affects read-back, `@OnDelete` affects FK DDL, and `@Filter` requires testing lazy loaders and caches.

### "`@SQLRestriction` and `@Filter` are absolute tenant security barriers."

False. Native SQL, JDBC, and query/loader paths outside the applicable contract can bypass them. Enforce authorization and data-tier protections per requirements.

### "`@ColumnDefault` initializes values on Java objects."

False. It describes a database default; Java field initialization and whether the DB applies its default are separate behaviors.

### "`@Check` validates values in Java when setters run."

False. `@Check` primarily supplies DDL metadata for database constraints. Java validation is a separate mechanism.

### "Fewer SQL statements is always better."

False. One giant SQL statement with JOIN explosions, UNIONs, sorts, or heavy subselects can be slower than a few well-indexed queries. Measure actual query plans and latencies.

### "Switching DBs only requires swapping JDBC URL and Dialect."

False if schemas, data types, SQL fragments, triggers, indexes, and migrations depend on the DBMS. Evaluate portability across every layer.

## 32. Safe Rollout Process from Idea to Production

A practical workflow:

```mermaid
flowchart TD
    R["Business requirement"] --> A["Evaluate standard JPA vs. Hibernate extension"]
    A --> B["Identify API version and DB dialect"]
    B --> C["Design SQL, schema, and migrations"]
    C --> D["Real-DB integration tests"]
    D --> E{"Correct semantics and constraints?"}
    E -->|No| C
    E -->|Yes| F["SQL capture + execution plan"]
    F --> G{"Acceptable performance and ops?"}
    G -->|No| A
    G -->|Yes| H["Code review + ADR + CI matrix"]
    H --> I["Deploy and observe"]
```

**Design phase:** Adopt an extension only when it brings concrete benefits over standard JPA or simpler domain/query solutions.

**Implementation phase:** Keep SQL fragments short, avoid concatenating untrusted input, isolate database-specific logic in discoverable places, and document the target dialect.

**Testing phase:** Run a real DBMS via Testcontainers or integration environments using real migrations, testing reads, writes, bulk/native paths, caching, and constraints.

**Optimization phase:** Capture generated SQL, round-trips, `EXPLAIN` plans, and latencies on representative datasets rather than judging by SQL aesthetics.

**Operations phase:** Maintain a compatibility matrix, watch for schema drift, and monitor JDBC errors and query-plan regressions during upgrades.

## 33. Summary Way of Thinking for Any Extension

Remember three guiding questions:

**Question 1 — What does it depend on?**

```text
Standard Jakarta Persistence
    ↓
Hibernate annotations / SPI
    ↓
SQL Dialect and JDBC driver
    ↓
DBMS-specific functions, types, indexes, triggers
```

The further down you go, the more you need DBMS/version-specific tests and explicit migration plans.

**Question 2 — Which SQL phases does it impact?**

```text
SELECT    → @Formula, @SQLRestriction, @Filter, @Subselect, @JoinFormula,
            fetch strategies, JSON extraction

INSERT    → @ColumnTransformer, @JdbcTypeCode, converters, @Generated,
            DB defaults

UPDATE    → @ColumnTransformer, generated values, custom types,
            optimistic locking

DELETE    → @SoftDelete, @SQLDelete, @OnDelete, cascades

DDL       → @Check, @ColumnDefault, @OnDelete, JSON type,
            unique/FK/index constraints
```

This is a list of common impact points, not a claim that each annotation executes in only one phase.

**Question 3 — What evidence proves it works?**

- Round-trip data tests in a fresh persistence context.
- Actual SQL tests on the target dialect/DBMS.
- Schema/migration and constraint tests via direct JDBC.
- Query count, execution plan, and performance tests on hot paths.
- Edge-path tests: bulk/native SQL, caches, concurrency, upgrades.
- Documented fallback plan when changing providers or DBMSs.

**Conclusion:** Hibernate extensions are not "bad" for being less portable; they are tools to harness specific ORM and database capabilities. What matters is **quantifying dependencies, testing SQL where real data lives, and keeping clear alternatives**. When each extension has a clear justification, known blast radius, and matching test suite, applications benefit from advanced mapping while keeping upgrade, migration, and long-term operational risks under control.
