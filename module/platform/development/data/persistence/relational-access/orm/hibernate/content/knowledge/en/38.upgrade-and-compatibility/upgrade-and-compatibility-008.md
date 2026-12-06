# Auditing Legacy Configuration Whose Meaning Changed, Was Deprecated, or Changed Defaults

A Hibernate application can upgrade its version, compile without errors, and still behave incorrectly because **legacy configuration no longer carries the same meaning**. Some properties were renamed, some remain accepted for compatibility yet have no effect, APIs were removed, defaults changed, or the same setting value is interpreted differently after upgrading Hibernate, Jakarta Persistence, Spring Boot, the JDBC driver, or the database.

For instance, a setting that forced a specific `Dialect` may become redundant when modern Hibernate auto-detects the database; an old type mapping may become incompatible with the new type system; a query that previously accepted lenient syntax may be rejected by a stricter parser; or a property name remains in `application.yml` yet is no longer read due to a changed namespace or framework version.

Therefore, upgrading should not be just finding and replacing old property names. You must **audit every configuration setting by its observable behavior**:

1. Which component reads that setting?
2. Is the old value still supported in the target version?
3. Did its meaning or default change?
4. If the setting is removed, what is the new behavior?
5. Does that behavior match application requirements?
6. Are there tests proving pre- and post-upgrade behavior?
7. Can failures be detected and rolled back safely?

This lesson presents a methodology for inventorying Hibernate/JPA configuration, classifying valid, deprecated, removed, ignored, or default-changed settings; areas commonly affected when migrating Hibernate 5 to 6/7; handling `javax` to `jakarta`, `Dialect`, the type system, identifier generation, schema generation, query semantics, flushing, batching, caching, transactions, multi-tenancy, Envers, and logging; and finally a verification and upgrade rollout process.

---

## 1. Distinguishing Renamed, Deprecated, Removed, Ignored, and Default-Changed

These five states carry different consequences:

| State | Meaning | How to handle |
| --- | --- | --- |
| Renamed | Setting has a new name | Rename, verify value and semantics |
| Deprecated | Still runs, no longer recommended | Plan replacement; do not assume it lasts forever |
| Removed | API/property absent in target version | Replace with supported API/mechanism |
| Ignored/unknown | Runtime does not consume it or framework does not pass it down | Find the right config source and verify startup |
| Default changed | Runs without declaration, yet default behavior differs | Decide whether to keep new default or configure explicitly |

A property producing no error at startup **does not prove it is still active**. Some frameworks ignore unrecognized properties; some libraries keep compatibility aliases; some settings are read only when a specific feature runs.

### 1.1. A Surviving Key Does Not Guarantee Intended Effect

Suppose a file contains:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
```

The keys may still be valid, yet actual effectiveness also depends on:
- Whether the ID generator allows batching.
- How the JDBC driver supports batching.
- Transaction boundaries.
- Entity insert ordering and FK dependencies.
- Dialect/DBMS behavior.
- Batch failure handling.

You cannot see the property in a file and conclude the application is batching 50 inserts.

### 1.2. New Defaults Can Alter the Application Without File Edits

If the application previously omitted a property, it used the old version's default. After upgrading, the same config file picks up the new default. This is a real configuration change even with zero lines in a Git diff.

Therefore, compare **effective configuration** and runtime behavior, not just text files.

## 2. Distinguishing Hibernate, JPA, Spring Boot, and Database Configuration

A Spring Boot application typically has multiple property layers:

```text
application.yml
    |
    v
Spring Boot configuration binding
    |
    +--> spring.jpa.*
    |       |
    |       +--> Hibernate properties
    |
    +--> spring.datasource.*
    |       |
    |       +--> DataSource / JDBC pool
    |
    +--> spring.flyway.* / spring.liquibase.*
    |
    v
Hibernate bootstrap
    |
    +--> jakarta.persistence.*
    +--> hibernate.*
    +--> Dialect / JDBC driver
```

Namespaces are not arbitrarily interchangeable.

Example:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        format_sql: true
        jdbc:
          batch_size: 25
```

In Spring Boot:
- `spring.jpa.hibernate.ddl-auto` is the Spring Boot property configuring the schema action.
- `spring.jpa.properties.hibernate.*` passes properties down to Hibernate.
- `spring.datasource.*` configures the datasource/pool, not Hibernate.
- `spring.flyway.*` configures Flyway, not Hibernate's schema generator.

If you write:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        ddl-auto: validate
```

that produces a Hibernate key different from `spring.jpa.hibernate.ddl-auto`; do not assume Hibernate has a matching `hibernate.ddl-auto` property. Verify setting names against the exact component consuming them.

### 2.1. JPA Standard Properties vs Hibernate-Specific Properties

Example:

```properties
jakarta.persistence.schema-generation.database.action=validate
```

belongs to the Jakarta Persistence schema generation namespace.

Meanwhile:

```properties
hibernate.hbm2ddl.auto=validate
```

is the Hibernate-specific property used in traditional Hibernate configs.

Spring Boot adds its own abstraction:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

When upgrading, identify which properties are actually passed down by the framework, which are standardized by JPA, and which are Hibernate extensions.

## 3. Start with a Full Configuration Inventory

Do not search only for `hibernate.*` in `application.yml`. Configuration can reside in:

- `application-*.yml` and `.properties`.
- Environment variables and Kubernetes ConfigMaps/Secrets.
- JVM system properties.
- Command-line arguments.
- Spring profiles.
- `persistence.xml`.
- `hibernate.cfg.xml`.
- `META-INF/orm.xml`.
- Java bootstrap code and `Map<String, Object>`.
- Custom `HibernatePropertiesCustomizer`.
- `LocalContainerEntityManagerFactoryBean`.
- Test configurations.
- Build dependency constraints/BOMs.
- Database migration scripts.
- Runtime flags of connection pools/JDBC drivers.

An inventory should record both source and effective value:

| Field | Example |
| --- | --- |
| Property key | `hibernate.jdbc.batch_size` |
| Value | `25` |
| Source | `application-prod.yml` |
| Consuming component | Hibernate ORM |
| Source version | Hibernate 5.6 |
| Target version | Hibernate 6.6 |
| Status | Supported / deprecated / removed / default changed |
| Behavior to preserve | Batch DML inside transactions |
| Evidence | Startup logs, SQL/JDBC metrics, integration tests |
| Decision | Keep / replace / remove / configure explicitly |
| Owner | Responsible team/service |

### 3.1. Search Properties Across the Repository

Useful search queries during an upgrade:

```shell
rg -n -i "hibernate\.|javax\.persistence|jakarta\.persistence" .
rg -n "hibernate\.dialect|hbm2ddl|generator_mappings" .
rg -n "hibernate\.cache|hibernate\.jdbc|hibernate\.query" .
rg -n "@Type|UserType|BasicType|Dialect|Integrator" .
```

This finds static occurrences, not complete proof. Properties can be constructed dynamically from environment variables or Java code.

### 3.2. Search for Legacy APIs in Source Too

Changed properties may be only part of the picture. Search for:
- `javax.persistence.*`.
- `org.hibernate.Criteria`.
- Legacy Hibernate-specific query APIs.
- `TypeDef`, `@Type`, and custom `UserType`.
- Old `Dialect` classes.
- Old generator classes.
- Changed SPI interfaces.
- `Integrator`/event listener implementations.
- Custom SQL functions and type registrations.

Do not delete an API just because the IDE crosses it out as deprecated; first understand its call sites and current contract.

## 4. Pin Versions Before Auditing Configuration

Configuration can only be evaluated once you know exact versions for:
- Hibernate ORM.
- Hibernate Envers.
- Jakarta Persistence API.
- Spring Boot/Spring Framework/Spring Data.
- JDBC driver.
- Database server product/version.
- Connection pool.
- Migration tool.
- Java runtime.

There is no single uniform "Hibernate 6". Minor versions can add settings, alter behavior, or fix bugs. A property may be valid in one minor version yet absent in another.

### 4.1. Keep ORM and Envers Synchronized

If using Envers, the `hibernate-envers` dependency must match a compatible version line with `hibernate-core`. Manage via BOM/dependency management instead of upgrading one module independently.

### 4.2. Distinguish Hibernate Changes from Spring Boot Changes

A Spring Boot major upgrade can simultaneously change:
- Hibernate version.
- Jakarta Persistence API.
- Spring Data JPA.
- Default datasource/connection pool.
- Logging stack.
- Transaction manager integration.

If behavior changes, do not automatically blame Hibernate for everything. Isolate each layer using the dependency graph and effective configuration.

## 5. Hibernate 5 to Hibernate 6: `javax` to `jakarta` Namespace

This is a major binary/package compatibility change.

Old code:

```java
import javax.persistence.Entity;
import javax.persistence.Id;
import javax.persistence.ManyToOne;
```

New code:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
```

You cannot mix `javax.persistence` and `jakarta.persistence` annotations on the same persistence model expecting Hibernate 6 to treat them alike.

### 5.1. Dependencies Must Migrate Namespaces Too

Libraries integrating JPA, validation, transactions, and persistence annotations must be Jakarta-compatible. An old dependency might compile in the project yet fail to have its annotations recognized by Hibernate 6 at runtime.

Check:
- Entity annotations.
- Attribute converters.
- Lifecycle listeners.
- Persistence provider bootstrap.
- `persistence.xml`.
- Validation integration.
- Test fixtures and mocks.
- Whether third-party libraries accept `jakarta.persistence`.

### 5.2. XML Descriptors and Service Providers

If using `persistence.xml`, `orm.xml`, or custom provider bootstrap, check XML namespaces/schema versions and provider classes. Do not migrate Java imports while forgetting XML metadata.

## 6. Hibernate 6: Legacy Queries and Criteria API Need Migration

Hibernate 5 had the legacy Criteria API:

```java
Criteria criteria =
    session.createCriteria(PurchaseOrder.class);
```

The legacy `org.hibernate.Criteria` API was removed in Hibernate 6. For dynamic queries, use the JPA Criteria API:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    query.from(PurchaseOrder.class);

query.select(root)
    .where(cb.equal(root.get("status"), OrderStatus.PAID));

List<PurchaseOrder> result =
    em.createQuery(query).getResultList();
```

Or use HQL/JPQL, repository queries, and an appropriate query builder.

### 6.1. Do Not Mechanically Convert Every Legacy Criteria to JPQL Strings

Legacy Criteria may use:
- Projections.
- Result transformers.
- Aliases.
- Detached criteria.
- Restrictions.
- Custom SQL projections.

Map each use case intentionally to JPA Criteria, HQL, DTO projections, or controlled native SQL. Test result shapes, null handling, joins, ordering, and pagination.

### 6.2. Legacy Result Transformers

Legacy transformer APIs changed across Hibernate versions. If code uses `setResultTransformer`, check replacement APIs such as tuple/list transformers in the target version or switch to DTO constructor projections.

Do not merely suppress deprecation warnings and let legacy APIs become a blocker on the next major upgrade.

## 7. Hibernate 6: Stricter HQL Parser and Query Semantics

Hibernate 6 has a new query engine/HQL implementation compared to previous generations. Queries previously accepted by lenient parsing or permissive behavior may need clearer rewrites.

Areas to check:
- Implicit joins.
- Path expressions.
- Type compatibility in comparisons.
- Enum/string/numeric literal handling.
- `GROUP BY` and aggregate expressions.
- Subqueries.
- Collection functions.
- Native query result mapping.
- Pagination and fetch joins.
- Parameter binding.
- Function registration.

Ambiguous query example:

```java
select o
from PurchaseOrder o
where o.customer = :customerId
```

If `customer` is an association, the parameter should have the entity type or the query should compare the identifier explicitly:

```java
where o.customer.id = :customerId
```

Do not rely on legacy provider implicit conversions.

### 7.1. Test Query Results, Not Only Query Parsing

A query can run yet return a different row count due to join cardinality, null semantics, or duplicate elimination. Each critical query needs fixtures covering:
- No association.
- One association.
- Multiple child rows.
- Null values.
- Duplicate-looking data.
- Tenant boundaries.
- Sorting and paging.

## 8. `DISTINCT` and Fetch Joins: Re-Examine Expectations Across Versions

In Hibernate 6, entity results from fetch joins are deduplicated by entity identity in many cases; legacy code often added `DISTINCT` to remove duplicate root references.

This does not mean `DISTINCT` is always useless:
- SQL `DISTINCT` still carries semantics at the query/database layer.
- Projection/scalar results can differ from entity results.
- Query shape and provider version still matter.
- `DISTINCT` should not be used to cure row multiplication when paginating collections.

When upgrading, verify:
- Root entity count returned.
- SQL row count.
- Collection completeness.
- Count queries.
- Pagination with collection fetches.
- Query plans and in-memory pagination warnings.

### 8.1. Paginating Collection Fetches

Guardrail setting available in supporting versions:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

With Spring Boot:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        query:
          fail_on_pagination_over_collection_fetch: true
```

This setting helps detect queries combining pagination with collection fetches that could force in-memory pagination. Check the exact property name and behavior on your target version.

## 9. Hibernate 6: Type System and Custom Types

Hibernate 6 substantially changed type system internals. Legacy code may use:
- `BasicType`.
- `SqlTypeDescriptor`.
- `JavaTypeDescriptor`.
- `@Type(type = "...")`.
- `@TypeDef`.
- Custom `UserType`.
- `TypeContributor`.

Extension points may have changed signatures or registration mechanisms. Do not copy a Hibernate 5 custom type into Hibernate 6 and merely fix imports until it compiles.

### 9.1. Distinguish Java Type and JDBC Type

When debugging mappings, clarify:
- Java representation.
- JDBC type.
- SQL type selected by `Dialect`.
- Whether a converter participates.
- Column definition in migrations.
- How Envers writes and reads that same type.

For example, `UUID` can be stored as native UUID, binary, or character depending on DBMS/configuration. The same Java type does not necessarily share the same SQL representation across two Dialects.

### 9.2. `AttributeConverter` or Custom Hibernate Type?

If you only need to convert a Java value to a basic database value, Jakarta Persistence `AttributeConverter<X,Y>` is usually more portable.

If you need JDBC-type-specific behavior, multi-column mappings, or database-specific operations, a custom Hibernate type may be required. Choose the abstraction by requirement, not old habit.

### 9.3. `@Type` API Changes

Newer Hibernate versions have a `@Type` API different from old string-name syntax. Legacy mappings like:

```java
@Type(type = "json")
private Map<String, Object> metadata;
```

should not be assumed portable to newer versions. Depending on version/dialect, you may use `@JdbcTypeCode(SqlTypes.JSON)` or a suitable custom type.

Test both live persistence and Envers historical reads.

## 10. `@TypeDef` and Custom Type Registration

If legacy code uses `@TypeDef`/`@TypeDefs`, check:
- Does the annotation still exist in the target version?
- Where is type registration performed?
- Which class or annotation parameters does the new `@Type` require?
- Does the custom type handle deep copy/mutability properly?
- Is query parameter binding compatible?
- Can Envers serialize/restore that type?

Do not replace every custom type with JSON just to shrink code. Preserve schemas, index/query semantics, and data compatibility.

## 11. Dialect: Manual Configuration May Be Redundant or Invalid

Legacy configuration:

```properties
hibernate.dialect=org.hibernate.dialect.PostgreSQL10Dialect
```

In modern Hibernate, Hibernate can usually infer the `Dialect` from JDBC metadata. Specifying a concrete class may be unnecessary, and several legacy dialect classes were merged, deprecated, or moved to separate modules depending on version.

### 11.1. Do Not Delete `hibernate.dialect` Blindly

Before removing it:
- Verify JDBC metadata is accessible at bootstrap.
- Verify DB product/version is detected accurately.
- Check custom dialect overrides.
- Verify test and production environments share the same database family.
- Check startup when database proxies/drivers return unusual metadata.

If using a custom `Dialect` or database compatibility layer, explicit configuration may still be needed.

### 11.2. Some Dialect-Specific Classes May Live in Another Module

For less common or legacy databases, dialects may no longer reside in the core artifact in newer versions and may require `hibernate-community-dialects` or a corresponding module.

Check actual dependencies and classpaths; do not guess new class names from old class names.

### 11.3. A Dialect Is Not a Server Compatibility Switch

Forcing a `Dialect` class does not install features into the database. Server version, JDBC driver, and extensions still determine whether the database can execute the SQL.

## 12. `hibernate.id.new_generator_mappings` and Identifier Migration

Hibernate 5 had the historical setting:

```properties
hibernate.id.new_generator_mappings=true
```

This setting governed how Hibernate used newer identifier generators vs legacy mappings in earlier generations. In modern versions, do not treat this as a toggle you can freely flip to preserve all legacy behavior; check the target version and migration guide.

### 12.1. Checking SEQUENCE Allocation

Mapping:

```java
@SequenceGenerator(
    name = "orderSeq",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "orderSeq"
)
```

must match the database sequence and Hibernate/DBMS optimizer behavior. If the legacy app used a different allocation size or incompatible sequence increment, upgrading can trigger warnings, errors, or altered ID allocation.

Test:
- Multiple inserts.
- Application restarts.
- Multiple instances.
- Rollbacks and sequence gaps.
- Non-duplicate IDs.
- Generator schema validation.
- Existing data with IDs higher than the current sequence.

Do not assert contiguous IDs; verify uniqueness and zero collisions with existing data.

### 12.2. `AUTO` Does Not Promise the Same Generator Across All Dialects

`GenerationType.AUTO` lets the provider pick a strategy per database/provider. When changing DBMS or Hibernate version, the chosen strategy may differ.

If the application relies on specific batching, ID availability, or schema behavior, use an explicit strategy and test on the production DBMS.

## 13. Schema Generation: `hbm2ddl.auto` and JPA Schema-Generation Properties

Traditional Hibernate setting:

```properties
hibernate.hbm2ddl.auto=validate
```

Common values include `none`, `validate`, `update`, `create`, `create-drop`. Spring Boot has its own property:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

Jakarta Persistence has schema-generation properties:

```properties
jakarta.persistence.schema-generation.database.action=none
```

These properties belong to different abstractions; do not set multiple sources with conflicting values and guess which wins.

### 13.1. Defaults Depend on Environment and Framework

Spring Boot may pick different default DDL actions depending on embedded database, datasource, and framework version. Thus, omitting `ddl-auto` when upgrading Spring Boot can change behavior even if Hibernate properties did not change.

For production schemas managed by Flyway/Liquibase, explicitly configure `validate` or an appropriate policy instead of relying on defaults.

### 13.2. `update` Is Not a Migration Engine

Hibernate schema `update` does not replace versioned migrations:
- Cannot fully express data backfills.
- Cannot manage rollouts compatible with multiple app versions.
- Does not offer controlled rollbacks like a migration plan.
- May not handle every DDL/constraint/index as intended.
- Does not guarantee audit history migrates accurately.

## 14. Naming Strategies and Schema Naming Drift

Hibernate has implicit and physical naming strategies. Spring Boot can also provide naming defaults.

A field:

```java
private String createdAt;
```

may map to `created_at` under the current naming strategy. When changing Spring Boot/Hibernate or custom naming strategies, table/column names may change.

Check:
- `hibernate.implicit_naming_strategy`.
- `hibernate.physical_naming_strategy`.
- Spring Boot naming strategy defaults.
- `@Table`, `@Column`, `@JoinColumn`.
- Audit table naming.
- Sequence/table generator names.
- Quoted identifiers.
- Schema/catalog.

### 14.1. Do Not Change Naming Strategies Without a Migration

If the new version produces different column names while migrations keep old names, Hibernate may report missing columns or generate invalid queries. With Envers, naming drift also affects `_AUD` tables and join tables.

To preserve an existing schema, configure the strategy explicitly or declare explicit column/table names. Pick one contract and test against migration-created schemas.

## 15. SQL Types and Default Mappings Can Change

Types to check when upgrading:
- Boolean.
- UUID.
- Enum.
- JSON/JSONB.
- ARRAY.
- `BigDecimal`.
- `Instant`, `LocalDateTime`, `OffsetDateTime`.
- LOB/BLOB/CLOB.
- Nationalized strings.
- Binary data.
- Custom database types.

Hibernate 6's type system and `Dialect` may pick different SQL types than older versions. This affects DDL validation, bind parameters, indexes, query operators, and Envers audit columns.

### 15.1. Enum Mapping

`@Enumerated(EnumType.ORDINAL)` stores the enum ordinal; adding/reordering constants changes the meaning of old data. `STRING` stores the enum name; renaming constants can break parsing of old data.

When upgrading, do not switch `ORDINAL` to `STRING` without a data migration. If the domain needs stable codes, consider an `AttributeConverter` mapping enums to explicit business codes.

### 15.2. Decimal Precision/Scale

Compare `precision`/`scale` of live and audit columns. A `Dialect` may pick different numeric types or precision limits. Test boundary values and historical data round-trips.

### 15.3. Timestamp/Timezone

Clarify the semantics of each Java temporal type. Do not change `LocalDateTime` to `Instant` just because the database column is `TIMESTAMP WITH TIME ZONE`; that changes meaning and requires data and API migrations.

## 16. JDBC Timezone and Temporal Behavior

Configuration:

```properties
hibernate.jdbc.time_zone=UTC
```

can affect how Hibernate binds/extracts JDBC timestamp values in applicable mappings.

When upgrading versions:
- Confirm the property is still supported.
- Check the JDBC driver.
- Check column types.
- Check the JVM default timezone.
- Check the DB session timezone.
- Test DST boundaries and offsets.
- Compare instants rather than formatted display strings when the domain represents absolute time.

Do not use `hibernate.jdbc.time_zone` to mask a schema storing local wall-clock time while the app assumes UTC.

## 17. Query Plan and Default Query Behavior

Query settings that may have changed or been added across versions:
- `IN`-clause parameter padding.
- Query plan cache sizing.
- Collection fetch pagination behavior.
- Batch fetching.
- Query timeout handling.
- SQL comments.
- HQL parser strictness.
- Null precedence.
- Function registration.

Do not copy an old `hibernate.properties` file into a new version assuming every key still works. Verify against target-version behavior, logs, and API docs.

### 17.1. `hibernate.query.in_clause_parameter_padding`

When used, this setting can change JDBC placeholder counts by padding `IN` lists to improve statement plan/cache reuse on certain DBMSs. It does not change intended logical membership, yet alters SQL shape and parameter count.

Test:
- Empty list.
- Single item.
- Item counts near padding thresholds.
- Large item counts.
- DBMS parameter limits.
- Query plan/cache metrics.

Do not enable it solely because a benchmark on another DBMS showed gains.

## 18. Flush Mode and Auto-Flush

JPA/Hibernate flush modes control when SQL is emitted:
- `AUTO`.
- `COMMIT`.
- Hibernate-specific `ALWAYS`.
- Hibernate-specific `MANUAL`.

Upgrading Hibernate or changing the query engine can make certain queries trigger flushes differently than before. Test:
- Persist then query the same entity type.
- Persist then query another entity type.
- Native queries.
- Bulk updates/deletes.
- `saveAndFlush`.
- Transaction commit/rollback.

Do not use `MANUAL` to suppress SQL logs if code does not explicitly manage flushes. A shift in flush timing can cause constraint errors to surface in a different method than before.

## 19. JDBC Batching and Defaults

Common configuration:

```properties
hibernate.jdbc.batch_size=25
hibernate.order_inserts=true
hibernate.order_updates=true
```

Evaluate these settings against:
- Hibernate version.
- JDBC driver batch support.
- ID generation strategy.
- Versioned entities.
- SQL shape.
- FK ordering.
- Transaction size.
- DBMS parameter/packet limits.

### 19.1. Do Not Infer Batching from SQL Log Line Counts

SQL logs may print multiple statements even when the JDBC driver groups them into a batch. Use batch loggers/metrics or datasource instrumentation to confirm.

### 19.2. IDENTITY and Batching

With identity-generated IDs, Hibernate usually needs early `INSERT`s to retrieve generated keys; entity insert batching can be restricted compared to sequence strategies. Do not upgrade expecting `batch_size` to boost throughput automatically if the generator prevents it.

### 19.3. Batch Ordering Can Change SQL Order

Enabling `order_inserts`/`order_updates` reorders actions for more effective batching. If the application depends on database trigger side-effect ordering, revisit that assumption. Referential integrity must be protected by mappings/constraints, not Java setter order.

## 20. Connection Handling and Transaction Defaults

Hibernate has connection handling modes and integrations with JTA/resource-local transactions. Spring Boot can manage the `DataSource` and transaction manager instead of Hibernate creating its own connection provider.

When upgrading:
- Check who owns the `DataSource`.
- Check auto-commit.
- Check isolation.
- Check connection release timing.
- Check JTA vs local transactions.
- Check connection pool defaults.
- Check transaction timeouts.
- Check multi-datasource routing.

Do not change a connection handling property just because it appeared in an old config file. First verify whether it is still supported and which transaction manager actually manages connections.

### 20.1. Do Not Call JDBC Connections Directly Outside Transaction-Aware Paths

A standalone `DataSource.getConnection()` may not participate in the same transaction as `EntityManager`. When combining Hibernate and JDBC, use Spring transaction-aware APIs or properly configured resource binding.

Test by writing via ORM, writing via JDBC, and rolling back a transaction to prove both writes are truly atomic if required.

## 21. Second-Level Cache and Query Cache

Settings:
- `hibernate.cache.use_second_level_cache`.
- `hibernate.cache.use_query_cache`.
- Region factory/provider.
- Cache concurrency strategy.
- Query cache layout.
- Minimal puts.
- Region prefixes.

must be audited alongside the cache provider and Hibernate version.

Do not assume cache integration still works just because the cache provider dependency remains on the classpath. SPIs/region factories can change; the cache provider must be compatible with the new version.

### 21.1. Default Cache May Still Be Disabled

Second-level and query caches typically require explicit enabling; do not assume upgrading enables or disables caching automatically. Check effective settings and runtime statistics.

### 21.2. Cache Invalidation After Native SQL

Native/JDBC writes may not synchronize caches like managed entity updates do. If code relies on cache consistency, test:
- ORM update.
- Bulk HQL update.
- Native SQL.
- External writers.
- Multi-node invalidation.
- Query cache results.

Do not compare responses only within the same Persistence Context.

## 22. Bytecode Enhancement and Lazy Loading

Hibernate bytecode enhancement can support:
- Lazy attribute loading.
- Dirty tracking.
- Association management.
- Inline dirty checking.

Build plugins and enhancement options change across Hibernate major versions. An old Maven/Gradle configuration may no longer have the right plugin goal/extension or enhancer options.

Check:
- Build plugin version.
- Entity class enhancement actually applied.
- Runtime classpath.
- Lazy basic fields.
- Dirty tracking correctness.
- Tests running on enhanced classes.
- Whether dev/test/prod builds share the same enhancement pipeline.

Do not enable enhancement options without understanding entity instrumentation and test behavior. IDE tests running from plain sources may differ from enhancer-processed artifacts.

## 23. Logging Categories Change Across Hibernate Versions

Legacy config may use Hibernate 5 binder/extractor loggers. Hibernate 6/7 has new logging categories for SQL and JDBC bind/extract.

Common examples on Hibernate 6/7:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
logging.level.org.hibernate.orm.jdbc.extract=TRACE
```

Check your target version and logging backend. If bind values do not appear, the old category may no longer apply or the log level/filter may block them.

### 23.1. Logging Is Not Auditing

Bind logs can contain PII, credentials, or financial data. Do not leave `TRACE` enabled long-term just to inspect a migration. Use test environments, redaction, access controls, and bounded enablement windows.

## 24. Envers: Audit Settings and Schema Together

If using Envers, settings may include:
- `audit_table_suffix`/prefix.
- `revision_field_name`.
- `revision_type_field_name`.
- `revision_on_collection_change`.
- `store_data_at_delete`.
- `audit_strategy`.
- `withModifiedFlag`.
- Custom revision entity/listener.

Upgrading Hibernate/Envers requires:
1. Aligning core and Envers versions.
2. Checking whether property keys remain valid.
3. Inspecting the revision table/columns.
4. Inspecting all `_AUD`/collection audit tables.
5. Testing historical queries.
6. Testing rollbacks and bulk DML.
7. Checking target audit modes and version-specific behavior.

### 24.1. DefaultAuditStrategy vs ValidityAuditStrategy

Switching strategies requires audit schema migrations/backfills. Do not change only the property:
- Validity strategy usually needs `REVEND`.
- May require a revision-end timestamp column.
- Historical queries and indexes differ.
- Write paths update the previous audit row.
- Concurrency/locking must be tested.

### 24.2. Custom Revision Entities

If a custom revision entity tracks actor/tenant/request ID, check:
- Generator and revision ID type.
- Column lengths/types.
- Listener behavior in background jobs.
- Non-null thread/request context.
- Compatible audit table migrations.
- PII retention in revision metadata.

## 25. Soft Delete Is a Version-Dependent Feature

Hibernate provides `@SoftDelete` in modern releases (starting in the 6.4 line). Legacy applications may use:
- `@SQLDelete`.
- `@Where` or `@SQLRestriction`.
- `@Filter`.
- Self-managed `deleted` flags.

When upgrading to a version supporting `@SoftDelete`, do not switch annotations merely because a new API exists. Evaluate:
- Query visibility.
- To-one associations.
- Collection tables.
- Restore paths.
- Native SQL.
- Envers integration.
- Cache invalidation.
- Missing targets.
- Unique indexes and FKs.

### 25.1. Do Not Mix Two Delete Mechanisms on the Same Entity

If `@SoftDelete` manages the delete indicator, do not simultaneously apply a custom `@SQLDelete`/static restriction on the same column without clarifying exact semantics. An entity could get double predicates or conflicting SQL updates.

## 26. Multi-Tenancy SPIs and Tenant Resolution

Hibernate supports multi-tenancy patterns:
- Database per tenant.
- Schema per tenant.
- Shared tables with tenant discriminator.

SPIs such as `MultiTenantConnectionProvider` and `CurrentTenantIdentifierResolver` can change across Hibernate major versions. Check:
- Method signatures.
- Tenant identifier lifecycle.
- Connection acquisition/release.
- Schema switching.
- Tenant-specific caches.
- Envers revision/audit isolation.
- Native SQL tenant predicates.
- Background jobs.

### 26.1. Test More Than Tenant Resolution

Create two tenants sharing the same logical IDs and test:
- Loading entities.
- Inserts/updates.
- Association joins.
- Composite FKs.
- `AuditReader` history.
- Cache keys.
- Schema routing.
- Transaction rollbacks.
- Native queries.

A resolver returning the right tenant ID at startup does not prove every query/audit path is isolated.

## 27. Custom Dialects, SQL Functions, and Integrators

Legacy code may extend `Dialect` to:
- Register SQL functions.
- Define column types.
- Adjust identity/sequence support.
- Customize limit/offset.
- Register JDBC types.

Hibernate 6 changed many areas of the type system and function registration. An old custom `Dialect` may fail to compile or override methods inaccurately.

Prefer extension points supported by the target version's documentation:
- Suitable function contributor/registration APIs.
- Type contributors or custom JDBC mappings.
- `Integrator`/service registration per the new SPI.
- `MetadataBuilderContributor`/bootstrap customization if still appropriate in that version.

Do not copy old `Dialect` overrides into a new version just to compile; check generated SQL and DDL on a real database.

## 28. Custom SQL: `@SQLInsert`, `@SQLUpdate`, `@SQLDelete`

Custom SQL annotations depend on:
- Bind parameter count and order.
- Identifier columns.
- Version columns.
- Generated columns.
- Result check style.
- Dialect syntax.
- Table/secondary table mappings.

Custom SQL still compiles because annotations hold strings, yet runtime can fail on bind indexes or update counts.

Test:
1. Entity insert.
2. Entity update.
3. Optimistic locking conflict.
4. Delete/soft delete.
5. Composite IDs.
6. Secondary tables.
7. Envers audit rows.
8. Rollbacks.
9. DBMS-specific syntax.

Do not assume an old `@SQLDelete` remains valid simply because the annotation still exists.

## 29. Stored Procedures, Functions, and Native Query Result Mappings

Upgrading the query engine/JDBC driver can affect:
- Procedure parameter registration.
- `REF_CURSOR` support.
- Named parameters in native SQL.
- Scalar result type inference.
- Entity result mapping.
- `Tuple`/constructor mappings.
- SQL function registration.
- `CallableStatement` behavior.

If the application uses stored procedures, write integration tests with the real DBMS and driver. An H2 stored procedure substitute does not prove production behavior.

## 30. Ignored Legacy Properties: How to Detect Them?

Signals:
- Startup logs show warnings about unrecognized/deprecated settings.
- Effective configuration lacks the key.
- SQL/DDL behavior stays identical despite changing the value.
- API getters or metadata show the default is still used.
- Runtime metrics do not reflect the expected feature.
- Behavioral tests fail to distinguish two opposite values.

How to verify:
1. Search for the property in target-version documentation/Javadocs.
2. Search the migration guide between source and target versions.
3. Check namespace/precedence.
4. Enable appropriate startup logging.
5. Write a test toggling the config value in opposite directions.
6. Observe runtime/SQL/metadata behavior.
7. Record decision: active, ignored, or unobservable.

Do not conclude a property is active just because no warning was logged; many settings log nothing when unknown.

## 31. Effective Configuration and Precedence

A final value can come from:
- Library defaults.
- `persistence.xml`.
- `hibernate.cfg.xml`.
- Spring Boot auto-configuration.
- `application.yml`.
- Profile-specific files.
- Environment variables.
- JVM `-D` flags.
- Command-line arguments.
- Programmatic overrides.

When upgrading, produce an effective configuration report per environment (dev/test/staging/prod) with secrets masked.

Do not log:
- Passwords.
- JDBC URLs containing credentials.
- Tokens.
- Encryption keys.
- Sensitive connection properties.

### 31.1. Two Properties for the Same Setting with Different Prefixes

Example:

```properties
spring.jpa.hibernate.ddl-auto=validate
spring.jpa.properties.hibernate.hbm2ddl.auto=update
```

This can create a conflict between Spring Boot's schema action and the Hibernate property. Do not let two sources control the same feature without understanding precedence. Pick one configuration with a clear owner.

## 32. Deprecated Configuration: Plan Replacement

A deprecated property/API does not always have to be removed in the exact upgrade commit, yet you need to:
- Identify the version introducing the deprecation.
- Identify the replacement.
- Verify whether the replacement shares the same semantics.
- Write tests guarding behavior.
- Update code/config.
- Remove the legacy setting.
- Confirm the warning disappears.
- Set a removal deadline before the next major upgrade.

Do not suppress warnings globally. A warning can signal an API scheduled for removal or behavior shifting to a new default.

## 33. Removed Configuration: Migrate by Capability

When a setting is removed:
1. Do not leave the old property expecting the runtime to ignore it safely.
2. Find the official replacement.
3. If no replacement exists, revisit the feature design.
4. If the behavior must stay, implement it via a supported extension point.
5. Write tests proving equivalent behavior.
6. Assess performance/security impact.
7. Update runbooks and configuration docs.

For example, when the legacy Criteria API is removed, do not look for a property to re-enable it. Migrate queries to JPA Criteria/HQL/DTO/native queries as appropriate.

## 34. Changed Defaults: Why Selectively Pinning Matters

Key defaults commonly worth inspecting:
- Spring Boot schema actions per environment.
- Naming strategies.
- Identifier generator behaviors.
- Query parser/strictness.
- Fetch behaviors.
- Batch/fetch sizes.
- Cache enablement.
- Connection handling.
- SQL logging.
- JDBC timezone.
- Envers audit strategy/settings.

Do not declare every property just to "lock down" Hibernate; that creates configuration debt and can block safe improvements in newer versions.

Explicitly pin only defaults affecting business contracts, schemas, consistency, security, or meaningful performance. For internal non-contract optimizations, accept new defaults after measuring.

## 35. Audit Table for Common Legacy Configurations

| Legacy setting/API | Area to check on upgrade | Decision question |
| --- | --- | --- |
| `hibernate.dialect` | Dialect auto-detection/class changes | Is there a custom Dialect or unusual metadata? |
| `hibernate.id.new_generator_mappings` | Identifier generators | Still supported in target; did ID allocation change? |
| `hibernate.hbm2ddl.auto` | Schema generation | Is it overridden by Spring Boot/JPA properties? |
| Legacy `javax.persistence.*` | Jakarta migration | Have all dependencies migrated namespaces? |
| `org.hibernate.Criteria` | Query API | Migrated to JPA Criteria/HQL? |
| `@Type(type="...")` | Type system | Does custom type use new API and audit support? |
| `@TypeDef` | Type registration | Is registration point still valid? |
| Custom `Dialect` overrides | Dialect SPI | Are method/type/function APIs still valid? |
| `@Where` | Static restriction | Should it move to `@SQLRestriction`/`@SoftDelete`? |
| `@SQLDelete` | Custom delete SQL | Are parameter/version semantics still right? |
| Legacy logging categories | Logging | Are bind/extract logger categories right? |
| Legacy cache provider | L2 cache SPI | Are `RegionFactory`/provider compatible? |
| `@Fetch`/`@BatchSize` | Fetching | Did SQL/query counts change? |
| Envers strategy setting | Audit schema | Do audit tables have matching columns/indexes? |
| `hibernate.jdbc.time_zone` | Temporal binding | Are instant/offset semantics preserved? |
| `hibernate.jdbc.batch_size` | JDBC batching | Do driver/generator actually batch? |
| `hibernate.order_inserts` | Action ordering | Does it affect trigger/side-effect assumptions? |
| `hibernate.query.*` | HQL/query engine | Did parser, pagination, and plan cache behavior change? |
| Connection handling settings | Transactions/pool | Are Spring/JTA managing connections? |
| Bytecode enhancement options | Build/runtime | Are entity artifacts actually enhanced? |

This table is a checklist, not a claim that every property inside was removed or changed defaults in the same version. Exact statuses must be checked against your source and target versions.

## 36. Build a Version Compatibility Matrix

A version matrix prevents vague statements like "new Hibernate":

| Component | Source version | Target version | Must verify |
| --- | --- | --- | --- |
| Java | Current runtime | Target runtime | Bytecode/API compatibility |
| Spring Boot | Old major/minor | New major/minor | Auto-config and property binding |
| Hibernate ORM | Old version | New version | APIs, defaults, SQL behavior |
| Envers | Old version | Compatible line | Audit schemas and revision queries |
| Jakarta Persistence | Old `javax`/Jakarta API | New Jakarta API | Namespace and spec behavior |
| JDBC driver | Old driver | New driver | Types/transactions/batching |
| DBMS | Old server version | New server version | Dialect capabilities |
| Migration tool | Old Flyway/Liquibase | New version | DDL/transaction behavior |

Do not upgrade all components simultaneously if regression causes cannot be isolated. If a BOM forces simultaneous upgrades, use a test matrix and release checkpoints to pinpoint changes.

## 37. Comparing Before/After Behavior with Golden Tests

Select critical use cases:
- Persist entities for each ID strategy.
- Update entities with `@Version`.
- Cascade persist/remove.
- Orphan removal.
- Composite IDs/FKs.
- Lazy/eager loading.
- Pagination + collections.
- Native queries.
- Custom types.
- Envers add/modify/delete.
- Soft delete/restore if applicable.
- Transaction rollbacks.
- Batch inserts.
- Multi-tenancy.

Run identical fixtures on old and new versions, comparing:
- Business/API results.
- Row counts and values.
- SQL types/constraints.
- Historical revisions.
- Transaction outcomes.
- Query counts/performance envelopes.

Do not snapshot every SQL string as a rigid golden file because aliases/formatting/statement order can change while semantics stay valid. Assert SQL details only when they are an intentional contract.

## 38. Test Startup and Bootstrap Separately

A smoke test booting `EntityManagerFactory`/Spring context can catch:
- Missing `Dialect` classes.
- Removed SPIs.
- Invalid properties.
- Type registration errors.
- Mapping metadata errors.
- Revision entity errors.
- Missing audit tables during validation.
- Incompatible dependencies.

Passing startup is not enough. Many errors appear only in specific queries, collection initialization, commits, or historical reads.

Separate:
1. Bootstrap test.
2. Mapping CRUD tests.
3. Query behavior tests.
4. Transaction tests.
5. Envers history tests.
6. Performance/observability tests.

## 39. Testing Schemas with Real Migrations

An upgrade test should cover two paths:

```text
Fresh install:
  empty database
      |
      v
  Flyway/Liquibase migrations
      |
      v
  Hibernate ddl-auto=validate
      |
      v
  ORM + Envers tests

Upgrade:
  schema version N + representative data
      |
      v
  migration N -> N+1
      |
      v
  Hibernate bootstrap
      |
      v
  read old audit revisions
      |
      v
  write new revision
      |
      v
  verify history and constraints
```

Do not let Hibernate `create-drop` generate a fresh schema in tests and conclude production migrations are fine.

### 39.1. Upgrade Fixtures Must Contain Representative Data

Include:
- Never-updated entities.
- Entities with many revisions.
- Deleted entities.
- Composite IDs.
- Collections.
- Null/large values.
- Legacy enum/type values.
- Historical rows created before new fields were added.
- Data capable of exposing unique/FK conflicts.

## 40. Testcontainers and the Exact DBMS

If production uses PostgreSQL, use a PostgreSQL container; if production uses Oracle, MySQL, or SQL Server, use an image complying with that DBMS's licensing and CI policy.

PostgreSQL skeleton:

```java
@Testcontainers
@SpringBootTest
class HibernateUpgradeIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry
    ) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.jpa.hibernate.ddl-auto", () -> "validate");
        registry.add("spring.flyway.enabled", () -> "true");
    }
}
```

This is a skeleton; real dependencies/imports, migrations, and application config are required. Pin DB image versions instead of `latest` for reproducible results.

### 40.1. Compatibility Mode Does Not Replace the Real DBMS

H2 in PostgreSQL mode is still H2. It does not prove:
- Partial indexes.
- JSONB operators.
- Deferred constraints.
- Locking semantics.
- Sequence behavior.
- DDL transaction behavior.
- JDBC driver binding.

Use the real DBMS for capabilities the application relies on.

## 41. Verify Active Properties Through Behavior

A good configuration test produces an observable difference.

For example, to verify batch size:
- Run the same fixture with batch size 0 and 25.
- Use JDBC/datasource instrumentation to record `addBatch`/`executeBatch`.
- Compare round trips or batch metrics.
- Keep transactions and generators equivalent.

To verify timezone:
- Persist a timestamp with a non-UTC offset.
- Read in a fresh context.
- Check instant and DB column semantics.

To verify query fetch behavior:
- Count `SELECT` statements.
- Check collection completeness.
- Check memory/query rows if paginating.

Do not test a property by asserting its existence in Spring's `Environment`; that proves Spring knows the key, not that Hibernate consumed it.

## 42. Differential Testing for Defaults

When suspecting a changed default:
1. Create a test profile omitting the property.
2. Record behavior on the source version.
3. Run the same test on the target version.
4. Create a target profile pinning the old value (if the property is still supported).
5. Compare behaviors.
6. Decide whether to accept the new default or configure explicitly.
7. Document the rationale in migration notes.

Examples:
- Before/after query counts.
- Generated ID patterns.
- Naming strategy output.
- Fetch SQL.
- Timestamp conversion.
- Cache statistics.
- DDL validation.
- Envers revision reads.

Do not assume pinning every old default is best. A new default may fix a bug or improve safety.

## 43. Performance Regressions Are Not Necessarily Config Regressions

After upgrading, SQL may differ without being wrong. Possible changes:
- SQL aliases/formatting.
- Join order.
- Batch grouping.
- Fetch plans.
- Type casts.
- Query plans due to different JDBC bind types.
- Number of prepared statements.
- Cache hits/misses.

Evaluate by:
- Result correctness.
- Rows scanned.
- Execution plans.
- Latency percentiles.
- DB CPU/IO.
- Network round trips.
- Lock waits.
- Heap/GC.
- Query count.

Do not revert a feature simply because SQL text does not match the old version.

## 44. Rolling Out Upgrades with Expand-Contract

When schema and application must change together:
1. Add new schema objects compatible with legacy code.
2. Deploy new application versions able to read old/new schemas per design.
3. Enable the new write path.
4. Backfill data.
5. Verify metrics and historical reads.
6. Switch reads.
7. Wait for all old instances to stop.
8. Remove old schemas/APIs in a later release.

With Envers, do not drop audit columns/tables while old binaries still write or read them.

### 44.1. Config Rollouts May Need Feature Flags

New behaviors like query fetch strategies, cache providers, or generators can be toggled via profiles/feature flags if designed for it. Avoid keeping conflicting configuration sources around long-term.

## 45. Application Rollback Does Not Roll Back Schemas

If the new app version migrated audit tables, rolling back to the old binary is not automatically safe:
- The old app may not understand the new schema.
- New revision entity columns may be required.
- Old type mappings may fail to read new SQL types.
- Old code may write incompatible data.

Define:
- Schema backward compatibility.
- Binary compatibility.
- Data migration reversibility.
- Backup/restore.
- Forward-fix paths.
- Conditions allowing rollback.

Do not run a down migration that deletes data just to match old code if new data cannot be represented in the old schema.

## 46. Deprecation Logging and Startup Warnings

In staging:
- Enable logs for Hibernate bootstrap and deprecation warnings.
- Collect warnings from custom code and dependencies.
- Identify which warnings stem from legacy configuration.
- Check whether warnings emit once or only on code execution.
- Do not silence loggers just to clean output before understanding warnings.

A warning is not always an immediate error, yet it can signal an API marked for removal or behavior moving to a new default in the next major release.

### 46.1. Do Not Treat Absence of Warnings as Proof

Unknown properties can be ignored with zero warnings. Look up documentation and run behavioral tests.

## 47. Troubleshooting: Legacy Configuration Has No Effect

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| Hibernate picks different `Dialect` | Auto-detection or old class | Check JDBC metadata and target version |
| `Dialect` class not found | Class moved modules/removed | Add right module or change `Dialect` |
| `javax` annotations ignored | Hibernate 6 uses Jakarta namespace | Migrate imports/dependencies/XML |
| Legacy Criteria fails to compile | API removed | Migrate to JPA Criteria/HQL/DTO |
| Custom type fails to compile | Type SPI changed | Port per new type system |
| `@Type(type=...)` fails | Annotation API changed | Use supported mapping/type registration |
| Schema validation fails | Naming/type/default mapping changed | Compare metadata and migrations |
| Different ID allocation | Different generator mapping/default | Check sequences, allocation size, optimizer |
| Sequence collision after deploy | Sequence state behind current data | Migrate sequence value and test multi-instance |
| Previously working query fails | Stricter HQL parser/type checking | Write explicit queries, test parameters |
| Page query reads too many rows | Collection fetch join + pagination | Two-phase IDs or batch fetching |
| Batch size set yet not batching | Incompatible generator/driver/transaction | JDBC instrumentation and ID strategy |
| SQL logs lack bind values | Old logger category or wrong level | Use version-appropriate category |
| L2 cache inactive | `RegionFactory`/provider incompatibility | Check provider SPI/version |
| Timestamp shifted | JDBC timezone/column semantics | Round-trip `Instant`/offset on real DB |
| Envers insert fails | `_AUD` schema mismatch | Migrate audit tables and revision entity |
| Historical query fails after strategy change | Missing `REVEND`/backfill | Migrate Validity schema properly |
| Modified flag column missing | Mapping enables flags, migration forgot | Add columns and test `AuditReader` |
| `ddl-auto` runs unexpectedly | Different Spring Boot default/profile | Pin schema action explicitly |
| Property in YAML changes nothing | Wrong namespace/unknown/overridden | Trace property precedence and test effect |
| H2 passes, production fails | Different `Dialect`/DBMS behavior | Testcontainers with real DBMS |
| App rollback fails to start | Schema change broke old binary | Expand-contract and compatibility plan |
| Deprecation warning gone yet behavior wrong | Logger silenced or path unexecuted | Runtime tests and startup tracing |
| Native SQL skips cache/audit semantics | Bypasses ORM lifecycle | Separate cache/audit invalidation path |
| Boot upgrade changes column names | Default naming strategy changed | Pin strategy or migrate schema |

## 48. Checklist for Auditing a Legacy Setting

For every property/API, answer:

1. Which file, environment variable, or Java code declares the setting?
2. Which component consumes it: Spring, JPA, Hibernate, driver, pool, or DBMS?
3. Did the source version support it?
4. Does the target version still support it?
5. Is there a deprecation/removal notice?
6. What is the target version's default?
7. Is there an official property alias/replacement?
8. Did the namespace/prefix change?
9. Does another configuration source override it?
10. Does the setting affect the schema?
11. Does it affect existing data?
12. Does it affect transactions/consistency?
13. Does it affect security/tenant isolation?
14. Does it affect performance/SQL shape?
15. Is there a test proving its behavior?
16. Is there a DBMS-specific capability involved?
17. Are Envers/audit schemas involved?
18. Can it roll out and roll back safely?
19. Is there an owner and deadline to retire the legacy setting?
20. Is the decision and applicable version documented?

## 49. Migration Decision Table Template

| Property/API | Old version | Target version | Classification | Behavior to preserve | Action | Test |
| --- | --- | --- | --- | --- | --- | --- |
| `hibernate.dialect` | Old `Dialect` class | Auto-detect/custom | Review | DB-appropriate SQL | Keep or drop with justification | Bootstrap + SQL |
| `hibernate.id.new_generator_mappings` | Legacy setting | Version-dependent | Review/removal | ID uniqueness | Update generator mapping | Restart/concurrency |
| `hibernate.hbm2ddl.auto` | Hibernate schema action | Boot/JPA config | Review | Never auto-alter prod schema | Pin `validate` | Migration test |
| `javax.persistence.*` | `javax` namespace | `jakarta` namespace | Removed compatibility | Entity metadata | Port imports/deps | Bootstrap |
| Legacy Criteria | Hibernate Criteria | JPA Criteria/HQL | Removed | Query results | Rewrite | Query fixture |
| Custom `UserType` | Old SPI | New type system | API change | Type round-trip | Port | Live + audit |
| `hibernate.jdbc.batch_size` | Configured value | Same/new runtime | Verify | Batch writes | Keep/tune | JDBC metrics |
| Envers strategy | Default | Default/Validity | Explicit decision | Historical reads | Schema migration if changed | `AuditReader` |
| Naming strategy | Old default | New default/custom | Default drift | Column names | Pin or migrate | Schema validate |
| SQL logging | Old categories | New categories | Renamed/changed | Diagnostic visibility | Update loggers | Capture bind logs |

The `Review`/`version-dependent` labels are intentional: no single universal table can establish the status of every property across every version. Record exact source/target versions in real decisions.

## 50. Phased Upgrade Process

**Phase 1 — Inventory.** Collect dependencies, property files, XML descriptors, environment variables, Java bootstrap code, custom types, and Dialects.

**Phase 2 — Classify.** For each property/API, classify as supported, renamed, deprecated, removed, ignored, or default-changed. Record documentation sources and applicable versions.

**Phase 3 — Freeze Behavior Baseline.** Run tests on the old version and save business outputs, schemas, query counts, ID generation, transactions, and Envers history.

**Phase 4 — Port Compile-Time APIs.** Migrate Jakarta namespaces, Criteria, custom types, `Dialect`/SPIs, and event/listener code.

**Phase 5 — Migrate Schema.** Update live tables, sequences, constraints, audit tables, revision entities, indexes, and data backfills.

**Phase 6 — Pin Critical Configuration.** Explicitly declare defaults affecting schemas, correctness, security, or performance contracts.

**Phase 7 — Run DBMS-Specific Tests.** Use real migrations, `ddl-auto=validate`, and Testcontainers/DBMS matching production.

**Phase 8 — Differential Behavior Tests.** Compare outputs and transaction semantics between old and new versions; do not demand verbatim SQL text matches.

**Phase 9 — Observe Staging.** Monitor warnings, SQL, JDBC batches, latency, DB load, caches, and audit revision behavior.

**Phase 10 — Rollout.** Use expand-contract when schemas change; define binary/schema rollback conditions.

**Phase 11 — Remove Obsolete Configuration.** Once replacements are verified, remove legacy properties, dependencies, and compatibility code.

**Phase 12 — Record Support Matrix.** Document supported Hibernate, Envers, Spring, driver, and DBMS versions so future upgrades have a clear baseline.

## 51. Scenario Exercises

### Exercise 1 — Property Still in File

`hibernate.jdbc.batch_size=50` remains in YAML after upgrading. Can you conclude batching is active?

**Answer:** No. Confirm the property is passed to Hibernate, the ID strategy and driver permit batching, and measure JDBC `executeBatch`.

### Exercise 2 — Legacy Dialect

The application declares `PostgreSQL10Dialect`, yet the class is missing in the new artifact. What should you do?

**Answer:** Verify Hibernate version and DB server; use a supported/auto-detected `Dialect` or matching module, then test real SQL capabilities.

### Exercise 3 — `javax` and `jakarta`

Hibernate 6 runs, yet entities are not recognized. Source still imports `javax.persistence.Entity`. Why?

**Answer:** Hibernate 6 uses the Jakarta Persistence namespace; migrate annotations and compatible dependencies to `jakarta.persistence`.

### Exercise 4 — Legacy Criteria

`Session.createCriteria()` fails to compile after upgrading. Is there a property to re-enable it?

**Answer:** No. The legacy Criteria API was removed; migrate to JPA Criteria, HQL, or suitable queries/projections.

### Exercise 5 — Legacy Type

Custom `@Type(type="json")` no longer compiles. Should you replace it with `String`?

**Answer:** Not automatically. Determine SQL type/JSON query requirements, port to a supported mapping, and test live + Envers round-trips.

### Exercise 6 — Default Schema Action

After a Spring Boot upgrade, the test app unexpectedly generates schemas. Possible cause?

**Answer:** Spring Boot schema action defaults/profiles differ. Pin `spring.jpa.hibernate.ddl-auto` per environment and let a migration tool manage production schemas.

### Exercise 7 — Sequence Collision

Upgrading a generator creates duplicate-ID risk across two app instances. What do you inspect?

**Answer:** Sequence increment, `allocationSize`, optimizer, current sequence value, generator schema, and concurrent multi-instance tests.

### Exercise 8 — Query Parser

Legacy HQL compared an association object with a `Long` ID and now fails. Clear rewrite?

**Answer:** Compare `o.customer.id = :customerId` or bind an entity of the right type.

### Exercise 9 — Fetch Join

A paged query returns few roots while reading huge row counts. Will `DISTINCT` surely fix it?

**Answer:** No. Paginate root IDs first, then fetch the collection graph separately or use batching/DTOs.

### Exercise 10 — Bind Logging

The Hibernate SQL category still logs SQL, yet bind values are missing. Why?

**Answer:** Logger categories changed across Hibernate versions; configure `org.hibernate.orm.jdbc.bind` at `TRACE` for the matching version and protect PII.

### Exercise 11 — Cache Provider

After upgrading Hibernate, the cache dependency remains, yet zero L2 hits appear. What do you inspect?

**Answer:** `RegionFactory`/provider SPI compatibility, effective cache settings, region config, and runtime statistics.

### Exercise 12 — Envers Validity

`ValidityAuditStrategy` is enabled, yet commits fail due to missing `REVEND`. Why?

**Answer:** The audit schema was not migrated with revision-end metadata and appropriate backfill.

### Exercise 13 — Adding `@NotAudited`

Adding `@NotAudited` today removes the field from old audit rows?

**Answer:** No. Historical data still exists; a separate retention/remediation migration is needed.

### Exercise 14 — H2 Tests

Tests pass on H2 yet fail on PostgreSQL due to deferred FKs. Can you just change the `Dialect` on H2?

**Answer:** Not enough. Run tests on real PostgreSQL via Testcontainers because server/driver semantics differ.

### Exercise 15 — Default Timezone

Timestamps shifted after upgrading the driver. Just force `hibernate.jdbc.time_zone=UTC`?

**Answer:** Not necessarily. Inspect Java type, column type, JDBC driver, DB session timezone, and round-trip instant semantics.

### Exercise 16 — Deprecated API

A method is deprecated, yet tests still pass. Can you ignore it forever?

**Answer:** No. Identify its replacement, version removal risk, write tests, and plan removal before the next major upgrade.

### Exercise 17 — Ignored Property

There are no warnings, yet toggling a property from `true` to `false` does not change behavior. Conclusion?

**Answer:** Inspect namespace, precedence, consumer, and runtime code path; absence of warnings does not prove a property is active.

### Exercise 18 — SQL Text Changed

New Hibernate generates different SQL aliases and join orders, yet results are right and performance is better. Must you roll back?

**Answer:** Not solely because SQL text differs. Evaluate result semantics, query plans, latency, and DB resource usage.

### Exercise 19 — Binary Rollback

The new app migrated the audit schema and then rolled back to the old binary. Guaranteed to work?

**Answer:** No. The new schema may break compatibility with the old binary; expand-contract and a tested rollback plan are required.

### Exercise 20 — Configuration Freeze

Should you copy all legacy Hibernate defaults into explicit properties to freeze behavior?

**Answer:** Not by default. Pin only defaults affecting critical contracts after verification; avoid creating configuration debt and blocking safe improvements.

## 52. Official References

- [Hibernate ORM Migration Guides](https://hibernate.org/orm/releases/): release-by-release migration notes, API removals, deprecations, and behavioral changes.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/): configuration, identifiers, types, fetching, transactions, caching, and SQL behavior by version.
- [Hibernate ORM Javadocs](https://docs.hibernate.org/orm/current/javadocs/): API signatures, deprecations, and replacement documentation.
- [Hibernate ORM Logging](https://docs.hibernate.org/orm/current/logging/logging.html): logging categories and SQL/JDBC diagnostics.
- [Hibernate Envers](https://hibernate.org/orm/envers/): audit module, revision model, and compatibility.
- [Jakarta Persistence Specifications](https://jakarta.ee/specifications/persistence/): namespaces, entity mappings, queries, transactions, and schema-generation contracts.
- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/): property binding, JPA auto-configuration, datasources, and schema initialization.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/): repositories, query methods, paging, and persistence integration.
- [Flyway Documentation](https://documentation.red-gate.com/flyway): versioned migrations, validation, repair, and execution behavior.
- [Liquibase Documentation](https://docs.liquibase.com/): changelogs, changesets, rollback, and database support.
- [Testcontainers Documentation](https://java.testcontainers.org/): integration tests with real DBMSs.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/): SQL types, constraints, indexes, transactions, and server-specific capabilities.
- [MySQL Reference Manual](https://dev.mysql.com/doc/refman/): SQL dialect, types, indexes, transactions, and server version behavior.
- [Oracle Database Documentation](https://docs.oracle.com/en/database/): data types, sequences, constraints, transactions, and SQL capabilities.
- [Microsoft SQL Server Documentation](https://learn.microsoft.com/sql/): data types, identity, indexes, constraints, and transaction semantics.

**Version note:** There is no single "legacy" property list applicable uniformly to every application. The exact status of a setting/API depends on the source version, target version, Spring Boot BOM, driver, `Dialect`, and DBMS server. Examples in this lesson are points to investigate; when making decisions, consult the migration guide/Javadocs for your exact two versions and confirm via behavioral tests.

## Conclusion

Auditing legacy configuration is the process of determining the **actual behavior** of an application after upgrading. A property may be renamed, deprecated, removed, ignored, or remain valid yet no longer produce the same effect. A new default can alter schemas, identifier generation, queries, fetch plans, timezones, caching, or audit behavior even when zero config lines were edited.

Inventory configuration from every source, pin exact versions of Hibernate/Envers/Spring/driver/DBMS, cross-check migration guides of source and target versions, and classify each setting by consumer and semantics. For changes affecting data, schemas, transactions, security, or performance, back them with migrations and integration tests on a real DBMS; for deprecated/removed APIs, move to supported extension points rather than relying on guesswork compatibility.

A reliable upgrade is not the one with the fewest compile errors. It is the one where critical configurations are accounted for, behaviors to preserve are verified, new defaults are accepted deliberately, and rollout/rollback paths protect both data and history.
