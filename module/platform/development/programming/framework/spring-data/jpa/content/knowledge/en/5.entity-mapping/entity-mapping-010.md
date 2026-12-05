# Physical vs implicit naming strategies and reserved SQL keywords

A Java property named `externalReference` can be mapped to a column `external_ref`, while entity `PurchaseOrder` is stored in table `purchase_orders`. A repository can still declare `findByExternalReference(...)`, because model property names and database column names belong to two different layers.

In Spring Data JPA, mapping is handled by the JPA provider. When using Hibernate, you also need to understand how a logical name is determined and then converted into a physical name. The database then applies its own identifier rules, including case folding, quoting, keywords, and length limits. Many "table not found" or "column does not exist" errors stem from overlooking one layer in this chain.

This lesson uses Jakarta Persistence examples with Spring Boot 3.5 and Hibernate 6.6 as the reference for provider configuration. PostgreSQL examples are explicitly noted when they depend on database behavior; do not generalize those rules to every DBMS.

## 1. Four kinds of names to distinguish

| Name kind | Example | Where used |
|---|---|---|
| Java class and property names | `PurchaseOrder`, `externalReference` | Java code, mappings, property paths. |
| Entity name in the JPA model | `PurchaseOrder` or name set via `@Entity(name=...)` | JPQL and entity metadata. |
| Logical name of a relational object in Hibernate | Declared or inferred table/column name | Input to the physical naming strategy. |
| Physical identifier in the database | `purchase_orders`, `external_ref` | SQL, migrations, indexes, database privileges. |

The JPA entity name and logical table name can be related when not explicitly declared, but should not be treated as the same concept. Renaming an entity is not just changing a harmless label: it can affect JPQL as well as the inferred table name if the mapping relies on defaults.

Similarly, the name of a Spring repository bean does not determine the table name. Interface `PurchaseOrderRepository` can manage an entity stored in a table with a completely different name.

## 2. Name resolution flow in Hibernate

```text
Tên từ mô hình hoặc annotation
             |
             +--> Chưa có tên tường minh?
             |       |
             |       v
             |   ImplicitNamingStrategy suy ra logical name
             |
             +--> Đã có tên tường minh?
                     |
                     v
                 dùng tên logical được khai báo
                             |
                             v
                  PhysicalNamingStrategy
                             |
                             v
              Identifier cùng thông tin quoted
                             |
                             v
          SQL được render theo dialect và database
```

`ImplicitNamingStrategy` resolves names not explicitly specified in the mapping. `PhysicalNamingStrategy` transforms the logical name into the name used for the database. This is a Hibernate mechanism built around JPA mapping rules, not a standard API required of every JPA provider. [Hibernate 6.6: Naming Strategies](https://docs.hibernate.org/orm/6.6/userguide/html_single/#naming).

Important consequence: an explicit name in `@Table` or `@Column` skips the need to **infer** that name, but does not by default skip the **physical name conversion** step. If the strategy converts camelCase to snake_case, an explicitly declared name can still be transformed by that implementation.

Do not infer the final name simply by reading the annotation. Inspect the strategy, quoting, and generated SQL.

## 3. Explicit mappings for stable names

Example order entity:

```java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "external_ref", nullable = false, length = 64)
    private String externalReference;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String externalReference, Instant createdAt) {
        this.externalReference = externalReference;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }

    public String getExternalReference() {
        return externalReference;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

Meaning:

- `PurchaseOrder` is the entity name used in JPQL.
- `purchase_orders` is the table name supplied to the mapping.
- `externalReference` is the Java property.
- `external_ref` is the column name supplied to the mapping.

These snake_case names are chosen to match a schema with corresponding conventions. They still must match the project's physical strategy; a strategy that adds prefixes, changes abbreviations, or applies different rules can produce a different result.

`@Entity(name=...)` is not `@Table(name=...)`. If the goal is merely to map a legacy table while keeping existing JPQL, identify clearly whether you need to change the table name or the entity name.

## 4. JPQL, derived queries, and native SQL use different names

Illustrative repository:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByExternalReference(String value);

    @Query("""
            select o
            from PurchaseOrder o
            where o.externalReference = :reference
            """)
    Optional<PurchaseOrder> findUsingJpql(
            @Param("reference") String reference);
}
```

The example assumes `externalReference` has an appropriate uniqueness constraint when using an `Optional` return type; if data can have duplicates, choose the corresponding return contract and do not rely on a method name to enforce uniqueness.

In derived queries and JPQL, use the `externalReference` property. Do not change it to `findByExternalRef(...)` just because the SQL column is `external_ref`, unless the entity actually has a property with that name.

Native SQL, by contrast, references the physical schema:

```sql
select id, external_ref, created_at
from purchase_orders
where external_ref = ?;
```

The question mark here illustrates an SQL bind-value position. Table and column names must match the database; a physical naming strategy is not an arbitrary preprocessor rewriting every Java name inside native SQL.

By the same principle, `Sort.by("createdAt")` in APIs working with property paths typically uses the model property name, not automatically `created_at`. For native SQL and specialized sort mechanisms, check the specific contract rather than mixing the two namespaces.

## 5. What do implicit and physical strategies solve?

### ImplicitNamingStrategy

When a mapping does not explicitly specify a name, Hibernate needs to determine names such as tables, columns, join tables, or join columns based on context and strategy.

Example:

```java
@Entity
class DeliveryAddress {

    @Id
    private Long id;

    private String postalCode;
}
```

Without checking the configuration, do not assert the table is definitely named `DeliveryAddress`, `delivery_address`, or `delivery_addresses`. Pluralization is also not added automatically simply because a table holds a collection of records.

### PhysicalNamingStrategy

A physical strategy can transform logical names according to organizational conventions, such as separating words with underscores or applying agreed-upon abbreviations. It does not infer every business intent from a class name.

Spring Boot allows selecting strategies via:

```yaml
spring:
  jpa:
    hibernate:
      naming:
        physical-strategy: com.example.persistence.DatabaseNamingStrategy
        implicit-strategy: com.example.persistence.LogicalNamingStrategy
```

The two class names in the example are placeholders for the project's real implementations. You cannot simply declare a nonexistent class name and expect the framework to generate a strategy for you.

Spring Boot 3.5 has a default physical naming convention that typically converts camelCase to underscore-separated names. When you want to use a strategy that does not transform logical names, you can configure Hibernate's standard class:

```yaml
spring:
  jpa:
    hibernate:
      naming:
        physical-strategy: org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

Switching to this strategy changes how all mappings within the configuration scope are processed, not just one failing column. It also does not disable the database's case rules for unquoted identifiers. [Spring Boot 3.5: Hibernate Naming Strategy](https://docs.spring.io/spring-boot/3.5/how-to/data-access.html#howto.data-access.configure-hibernate-naming-strategy).

## 6. Explicit names still need to be checked against the strategy

Consider:

```java
@Table(name = "LegacyOrder")
```

There are two distinct questions:

1. Does Hibernate need to infer the table name from the entity name? The name is already declared, so it does not need to infer via that default branch.
2. Does the strategy transform `LegacyOrder` into another form? You still must check the active physical strategy.

This is why one developer reads the annotation and looks for a table `LegacyOrder`, while the application's SQL references a different name.

For legacy schemas, you can choose:

- Explicit mappings together with a strategy suited to the schema.
- A dedicated strategy for identified repeating conventions.
- Separate persistence unit configurations when schema groups genuinely follow different conventions.

Do not modify a global strategy to fix a single table without checking the remaining entities. Names currently working under the old strategy could all change at once.

With a custom strategy, preserve the `Identifier` quoted metadata properly, handle null as required by the API, and avoid normalizing names that must be preserved when the contract forbids it. Quoting does not automatically guarantee every custom strategy will stop transforming the name text.

## 7. Case sensitivity is also governed by database rules

PostgreSQL is a clear example:

```sql
select * from PurchaseOrder;
```

Unquoted identifiers are folded to lowercase by PostgreSQL. This name does not turn into `purchase_order`; adding underscores, if any, belongs to a different naming layer.

Conversely:

```sql
select * from "PurchaseOrder";
```

references the quoted identifier with the corresponding uppercase/lowercase letters. Under PostgreSQL rules, unquoted `foo`, `FOO`, and `"foo"` refer to the same name form, whereas `"Foo"` is a different name. [PostgreSQL 17: Identifiers and Keywords](https://www.postgresql.org/docs/17/sql-syntax-lexical.html#SQL-SYNTAX-IDENTIFIERS).

Therefore, the following three names must not be treated as equivalent in every case:

```text
purchase_order
purchaseorder
PurchaseOrder có quote
```

Do not apply PostgreSQL rules to all databases. DBMSs can differ in folding, collation, case sensitivity, and related settings. Environmental differences can also cause a naming bug to appear only when moving from local to a server.

An unquoted uppercase name in a migration file does not mean the database definitely stores and requires that name in uppercase. Read the actual metadata and the DBMS's rules.

## 8. When names collide with SQL keywords

Short names like `order` or `group` easily collide with keywords and cause syntax errors in identifier positions. Keyword lists depend on the database, version, and sometimes usage context, so consult the target documentation.

### Preferred option for new schemas: meaningful naming

Example:

| Risky or overly generic name | More contextual name |
|---|---|
| `order` | `purchase_orders`. |
| `group` | `customer_group` or `permission_group`. |
| `value` | `setting_value` or a specific quantity name. |
| `key` | `setting_key` or a contextual identifier. |

The table shows naming suggestions, without asserting every word on the left is reserved on every DBMS.

Renaming in Java is an option, though you can often keep an appropriate domain name and map to a safer SQL name via annotations. What matters is avoiding overly generic words that make schemas and queries hard to read.

### Legacy schemas: quote identifiers intentionally

If a table is required to be named `order`, you can map a quoted identifier in the name string:

```java
@Entity(name = "LegacyOrder")
@Table(name = "\"order\"")
class LegacyOrder {

    @Id
    private Long id;

    @Column(name = "\"group\"")
    private String customerGroup;

    protected LegacyOrder() {
    }
}
```

This is a condensed mapping snippet; Jakarta Persistence imports are as in earlier examples. The `\"` in Java code represents a double quote character inside the name value. Hibernate uses the quoted metadata to render the identifier per dialect. Quoted identifier mechanisms are described in Hibernate documentation. [Hibernate 6.6: SQL Quoted Identifiers](https://docs.hibernate.org/orm/6.6/userguide/html_single/#mapping-quoted-identifiers).

If you also need to preserve mixed case of a legacy schema, verify the physical strategy does not alter that name. A schema creating table `"Order"` may differ from table `"order"` on a database that distinguishes quoted case.

Do not use single quotes as a universal way to quote identifiers. In standard SQL, single quotes typically represent string literals, while identifier quoting is a separate concept. DBMS-specific syntax should not be mixed arbitrarily into mappings that need portability.

## 9. Global quoting and auto-quoting keywords

Hibernate provides options such as:

```yaml
spring:
  jpa:
    properties:
      hibernate.globally_quoted_identifiers: true
```

and mechanisms for detecting keywords to quote the corresponding names. These are broad-scope policies, not local fixes for every naming error. The settings are defined in `MappingSettings`. [Hibernate 6.6: Mapping Settings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/MappingSettings.html).

Before enabling global quoting, check:

- Was the current schema created with quoted or unquoted names?
- What case text does the naming strategy produce?
- Do migrations and native SQL use the same identifier contract?
- Do views, sequences, join tables, and other access tools match?
- Are mappings with `columnDefinition` or custom SQL fragments affected?

Enabling quoting does not rename objects already existing in the database. Nor does it rewrite all native SQL written by the application. A system currently working via case folding may look up the wrong object if switched to quoting with different casing.

Keyword auto-quoting relies on the dialect's knowledge and corresponding metadata. It does not replace reviewing keywords, schemas, and the actual database version.

## 10. Schemas, catalogs, and related names

When a table belongs to a separate schema, declare the appropriate parts individually:

```java
@Table(name = "purchase_orders", schema = "sales")
```

Do not concatenate `sales.purchase_orders` into a single name and expect every provider to split the schema the same way, especially when quoting is involved. Schemas and catalogs are concepts with differing support and rules across databases.

For associations, continue distinguishing Java paths from SQL names:

```java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

- `customer` is the association property in the entity.
- `customer_id` is the declared join column name.
- `mappedBy`, if used on the inverse side, references the owning property name in the Java model, not automatically the column name `customer_id`.

Sequence names, join tables, unique constraints, foreign keys, and indexes also need conventions. Do not standardize only table/column names and leave other objects dependent on undocumented defaults.

Annotations related to constraints or indexes primarily matter for metadata and provider-driven schema generation. If production manages schema via migrations, the migration itself must create the desired objects; an annotation is not automatically a change to a deployed database.

## 11. Length, abbreviations, and collision risk

Names automatically generated from multiple parts can become very long, such as table name plus column, constraint, and prefix. Identifier limits vary by database.

PostgreSQL typically has a default limit of 63 bytes for identifiers. This differs from claiming 63 Unicode characters will always fit. [PostgreSQL 17: Identifier Length](https://www.postgresql.org/docs/17/sql-syntax-lexical.html#SQL-SYNTAX-IDENTIFIERS).

Issues to consider:

- Two long truncated names can become indistinguishable or collide.
- Arbitrary abbreviation rules can map two distinct concepts to the same name.
- Changing uppercase/lowercase may not create two independent identifiers if the database folds case.
- Strategies that add prefixes can push names over the limit even if the original annotation was short.

Name constraints meaningfully enough and stably, such as an object-type prefix plus main table/column per convention. Before using a shortening algorithm, evaluate determinism and collision handling rather than blindly slicing strings.

A naming strategy is not a convenient place to inject a per-request changing tenant ID into a table name. That is a multi-tenancy and routing/separate-schema architecture problem requiring a different, suitable mechanism.

## 12. Synchronizing with migrations and native SQL

Suppose a migration creates:

```sql
create table purchase_orders (
    id bigint generated by default as identity primary key,
    external_ref varchar(64) not null,
    created_at timestamp with time zone not null,
    constraint uk_purchase_orders_external_ref unique (external_ref)
);
```

This is illustrative DDL for a DBMS supporting the corresponding syntax, not portable DDL for every database. Mappings and physical strategies must point to the identifiers the real migration created.

A renaming workflow must consider simultaneously:

```text
Entity mapping
    + naming strategy
    + migration
    + native SQL
    + view / report / tích hợp ngoài
    + tương thích khi rollout nhiều phiên bản
```

Editing `@Column(name=...)` does not rename the column in the database. Changing a Java field affects SQL names only if mapping is still implicit or affected by a strategy. The two kinds of refactors require different plans.

Do not rely on `ddl-auto=update` to infer a safe rename. The tool may not know whether you intend to rename a column or add a new one. For schemas with data and multiple consumers, use reviewed migrations according to project process.

When changing a physical strategy, the blast radius can be wide. List before/after final names, check native SQL, and plan compatibility across concurrently running versions, rather than only verifying the app boots on an empty database.

## 13. Verifying the names actually used

There are three sources to cross-check:

1. Mappings and effective configuration in the application.
2. SQL actually generated by Hibernate or DDL generated in a test environment.
3. Database metadata built by migrations.

Example enabling SQL logging in a development environment:

```yaml
logging:
  level:
    org.hibernate.SQL: debug
```

Logging SQL alone is sufficient for many naming issues. There is no need to enable bind-value logging containing sensitive data if the goal is only to inspect table/column names and quoting.

A configuration that can be used to check mapping/schema compatibility is:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

Validation helps catch some discrepancies checked by the provider, but does not replace checking all indexes, constraints, views, native queries, or migration contracts. Do not infer from "validate passed" that the entire schema and performance are correct.

When persistence testing is needed, use a schema created by real migrations and a database representative of the target environment. Persisting an entity, flushing, clearing the persistence context, then reading back avoids observing only the object sitting in memory. Also select key native queries and custom-named relations to test.

A passing H2 test does not guarantee quoting and keywords behave identically to PostgreSQL or another database. Compatibility modes also do not simulate every rule of the target DBMS.

## 14. Diagnosing naming errors in order

| Symptom | Priority checks |
|---|---|
| Table does not exist | What name does SQL use, which schema, how is it quoted, did a strategy rename it? |
| Column does not exist | Mapping property, physical column name, and real schema metadata. |
| JPQL reports entity not found | Entity name or class mapping, not just SQL table name. |
| Derived query reports missing property | Is the Java property path right; is a column name used instead of property name? |
| Syntax error near a short name | Does the name collide with a database/version keyword? |
| Fails only when changing environments | Case folding, strategy config, default schema, migrations, and database version. |
| Annotation is right but SQL differs | Physical strategy or customizer still acting after explicit name. |
| Enabling global quoting breaks table lookup | Do casing and quoted/unquoted contract match the old schema? |
| Constraint name collides or is truncated | Length limits and name generation/shortening rules. |
| JPQL runs but native query fails | Does native query still use old physical names or wrong dialect? |

Do not fix by immediately adding quotes to every name. First identify the real database name and which stage caused it to differ from expectations.

## 15. Conventions applicable in a project

A practical set of conventions should describe:

- Entity and property names following the Java model.
- Table/column names in a stable form, such as lowercase snake_case if appropriate for the database and organization.
- Whether singular or plural is used for tables, without relying on a nonexistent pluralization mechanism.
- Which names are declared explicitly to preserve schema contracts.
- The chosen strategy and how version changes are controlled.
- Keyword, quoting, and mixed-case policies for legacy schemas.
- Naming rules for indexes, constraints, and sequences along with length limits.
- Responsibilities for synchronizing with migrations, native SQL, and external systems.

Conventions should be illustrated with a few real entities and DDL. A single line "use Hibernate defaults" is insufficient when the application runs through Spring Boot, has custom beans, or changes provider/version.

## 16. Check your understanding

**If the column name is external_ref, must a derived query be called findByExternalRef?**

No. Derived queries normally follow Java properties. If the property is `externalReference`, use the corresponding property path.

**Does declaring @Table(name="LegacyOrder") guarantee SQL keeps that exact name?**

Not necessarily. An explicit name still needs to be checked alongside the physical strategy and the database's identifier rules.

**Is changing @Entity(name=...) the same as changing @Table(name=...)?**

No. Entity name serves the JPA/JPQL model, whereas Table specifies the table mapping. When implicit names remain, the two changes can interact yet still serve different roles.

**Does quoting a keyword automatically fix all native SQL?**

No. Native SQL and migrations must reference the same identifier per database rules. Mapping does not arbitrarily rewrite those SQL strings.

**Does enabling StandardImpl strategy make the database preserve all unquoted uppercase letters?**

No. The strategy does not transform logical names, but the database still applies case folding to unquoted SQL according to its rules.

**Does changing a column-name annotation automatically rename a column that already has data?**

No. You need a migration and an assessment of consumers sharing the schema, especially during multi-version rollouts.

**Why should names be verified against a representative database rather than just reading entity source?**

Because the final name is the result of mapping, naming strategy, dialect, quoting, and the actual schema. Reading one annotation only shows part of that chain.

Good naming design preserves the boundary between the Java model and the relational schema while making transformation rules predictable. When mappings, strategies, migrations, and queries share a clear naming contract, keyword errors and case differences become easier to prevent and diagnose.
