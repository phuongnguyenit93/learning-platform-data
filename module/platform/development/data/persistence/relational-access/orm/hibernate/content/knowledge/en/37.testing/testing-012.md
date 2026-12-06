# Testing Migrations, Envers, and Dialect-Dependent Capabilities

A Hibernate application can run fine on a development database yet fail in production because schema migrations failed to build audit tables, data types differ across DBMSs, sequences/identities were misconfigured, or an Envers query relies on SQL capabilities unsupported by the Dialect and database version.

When using Hibernate Envers, the schema does not stop at business tables. It also includes a revision table (typically `REVINFO`), audit tables (`*_AUD`), audit join tables for certain collections/associations, revision metadata columns, indexes, and related constraints. Every mapping change can ripple across multiple tables. A migration updating only the main table while forgetting the audit schema can let the app run certain operations and fail later when persisting, deleting entities, or querying history.

**Testing migrations, Envers, and Dialects must verify three contracts simultaneously:**

1. **Schema contract:** Flyway/Liquibase builds the right table structures, keys, indexes, data types, and revision metadata.
2. **ORM/audit contract:** Hibernate and Envers write, read, and query history accurately under the deployed mappings.
3. **DBMS/Dialect contract:** SQL, generators, data types, locking, constraints, and DDL are genuinely supported by the production database.

This lesson explains how to test Envers schemas across upgrades, audit strategy changes, revision entities, relationships, and data types; how to verify Dialect-dependent features; how to use Testcontainers with real migrations; and how to avoid tests that pass only because H2 or Hibernate auto-generated schemas in the test environment.

---

## 1. Distinguish Four Components in a Persistence Deployment

A system typically involves these layers:

```text
Java entities + Hibernate mappings
              |
              v
        Hibernate ORM
          + Envers
              |
              v
     SQL generation / Dialect
              |
              v
     JDBC driver + DBMS version
              |
              v
  Schema created by Flyway/Liquibase
```

Each layer can look fine alone yet conflict with another layer.

Examples:
- Entity declares `@Audited`, yet migrations never created `purchase_orders_AUD`.
- Migration created the audit table without `REV` or the right composite key.
- Mapping uses native UUID while DBMS/schema stores `CHAR(36)`.
- Envers switches to `ValidityAuditStrategy`, yet audit tables lack `REVEND`.
- A test passes on H2 while production PostgreSQL uses partial indexes, JSONB, or deferred constraints.
- Hibernate generates the test schema, causing tests to skip checking Flyway migrations.

Therefore, integration tests must start from an **empty database or an older schema version**, run real migrations, bootstrap Hibernate/Envers with the right Dialect, and perform real ORM operations.

## 2. Which Extra Schema Objects Does Envers Require?

Suppose an entity:

```java
@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {

    @Id
    private Long id;

    private String status;
    private BigDecimal total;
}
```

A common Envers schema looks like:

```text
purchase_orders
  id
  status
  total

purchase_orders_AUD
  id
  REV
  REVTYPE
  status
  total

REVINFO
  REV
  REVTSTMP
```

Actual names depend on:
- `@AuditTable`.
- `org.hibernate.envers.audit_table_suffix` and prefix.
- Naming strategies.
- Schema/catalog mappings.
- Custom revision entities.
- Audit strategy.
- Hibernate/Envers version.

Do not hard-code `_AUD` or `REVINFO` into tooling if the project configures custom names.

### 2.1. Common Column Roles

| Column | Role |
| --- | --- |
| Entity ID columns | Identifies the audited entity |
| `REV` | Revision where the audit row takes effect |
| `REVTYPE` | Change type: add, modify, or delete |
| Audited property columns | Values of audited properties |
| `REVEND` | Ending revision when using Validity strategy |
| Modified flags | Marks changed properties if `withModifiedFlag` is enabled |
| Revision metadata | Timestamp, actor/tenant metadata if using custom revision entity |

`REVTYPE` is normally represented by Envers's internal code; do not rely on a custom string. Envers provides `RevisionType` in its API to interpret it.

### 2.2. Audit Primary Keys Are Usually Composite Keys

An audit table normally has a primary key combining the entity identifier and revision:

```sql
PRIMARY KEY (id, REV)
```

If the entity has a composite ID, the audit primary key typically includes all ID components plus the revision.

Never create a PK on `id` alone: one entity requires multiple audit rows across revisions.

### 2.3. Revision Foreign Keys

Audit rows normally reference the revision metadata table via `REV`. Specific DDL and constraints must match your Envers version, audit strategy, and schema-generation settings.

Do not assume every association FK on the live table is mirrored identically on the audit table. Audit schemas serve temporal purposes; certain historical references should not be FK-constrained to live tables whose rows may be deleted.

## 3. Align Hibernate ORM and Envers Versions

Dependencies must be kept aligned:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-core")
    implementation("org.hibernate.orm:hibernate-envers")
}
```

In real applications, use the Hibernate BOM or Spring Boot dependency management so both modules share compatible versions. Never bump `hibernate-envers` independently to a different version from `hibernate-core` just to pick up an annotation or bug fix.

A diagnostic test can print the runtime version:

```java
String hibernateVersion =
    org.hibernate.Version.getVersionString();

System.out.println(hibernateVersion);
```

Do not put a version literal into test assertions if the build allows patch upgrades; instead log the version and run compatibility suites on the build-pinned version.

### 3.1. Inspecting the Dependency Graph

In Gradle:

```shell
./gradlew dependencyInsight \
  --dependency hibernate-core \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency hibernate-envers \
  --configuration runtimeClasspath
```

Goal: confirm:
- One runtime version is resolved for core.
- Envers matches that exact version line.
- No transitive dependency pulls in an older Hibernate version.
- CI and production artifacts share the exact dependency resolution.

These commands are strictly for dependency inspection; STEP 4 workers do not execute Gradle tasks for projects.

## 4. Flyway/Liquibase Must Own the Production Schema

When projects manage schemas via migrations, Hibernate is typically configured as:

```properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
```

Or Liquibase per the project.

Avoid `ddl-auto=update` to auto-mutate production schemas. With Envers, audit schemas evolve alongside mappings and audit strategies; unreviewed automatic schema edits risk data loss or inconsistent structures.

In integration tests:
1. Start the matching DBMS.
2. Run migrations.
3. Bootstrap Hibernate with `ddl-auto=validate`.
4. Persist/modify/delete audited entities.
5. Read history via `AuditReader`.
6. Inspect constraints, indexes, and audit data.

### 4.1. `validate` Does Not Replace Migration Tests

Hibernate schema validation catches certain mapping/schema mismatches, yet should not be treated as complete verification for:
- All indexes and partial indexes.
- All FK/unique constraints.
- Check constraints and deferrable behavior.
- Partitioning.
- Triggers/functions.
- DBMS extensions.
- Historical data and backfills.
- Application-managed schema objects.

Inspect DDL via database metadata or DBMS catalog queries whenever invariants are critical.

## 5. Generating an Envers Reference Schema for Comparison

A practical technique is using the exact Hibernate/Envers version, mappings, and Dialect to generate a reference schema in a separate test database. You can use Hibernate schema tooling/export or project test bootstrapping.

Goals:
- See which audit tables/columns Hibernate/Envers expects.
- Diff against Flyway/Liquibase migrations.
- Spot changes after Hibernate upgrades.
- Verify naming strategies and custom revision entities.

Never treat Hibernate-generated DDL as production migrations without review. Generated DDL is a **comparison reference**, while real migrations must be version-controlled and explicitly reviewed.

### 5.1. Schema Diffs Must Match Conditions

When comparing a reference schema against migration schemas, keep identical:
- Hibernate ORM and Envers versions.
- Dialect and database version.
- Naming strategy.
- Default schema/catalog.
- `@AuditTable`, `@SecondaryTable`, collection mappings.
- Audit strategy and modified flags.
- Revision entity.
- Custom types/converters.

If any factor differs, the diff may reflect configuration drift rather than a migration bug.

## 6. Migration Adding an Entity to Envers

Suppose `Customer` was previously unaudited:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;
    private String displayName;
}
```

Then auditing is enabled:

```java
@Entity
@Audited
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;
    private String displayName;
}
```

The migration must create the audit table and ensure the revision table exists:

```sql
CREATE TABLE customers_AUD (
    id BIGINT NOT NULL,
    REV INTEGER NOT NULL,
    REVTYPE SMALLINT,
    displayName VARCHAR(255),
    PRIMARY KEY (id, REV)
);
```

This is illustrative DDL; `REV` type, column names, and FKs must match your revision entity, generator, naming strategy, and database.

### 6.1. Enabling Auditing Does Not Create Past History

If Customer has 5 years of data yet Envers is enabled today, prior changes do not appear in `_AUD` automatically.

Options:
- Accept auditing starting from the new deployment.
- Create a controlled baseline revision for current state.
- Backfill from a trusted independent historical source.

Never fabricate fake revisions by copying current rows across old revisions. Doing so misrepresents history.

## 7. Adding an Audited Property: Update Both Live and Audit Schemas

Entity:

```java
@Audited
@Entity
public class Customer {
    @Id
    private Long id;

    private String displayName;

    private String preferredLanguage;
}
```

Migrations typically must add the column to both:
- `customers.preferred_language`.
- `customers_AUD.preferred_language`.

Example:

```sql
ALTER TABLE customers
ADD COLUMN preferred_language VARCHAR(20);

ALTER TABLE customers_AUD
ADD COLUMN preferred_language VARCHAR(20);
```

If the field has NOT NULL/default:
- Determine values for existing live rows.
- Determine the historical meaning for older audit rows.
- Do not populate current values into every historical revision if the value was unknown historically.

### 7.1. Never Fabricate Historical Values When Backfilling

Suppose `preferredLanguage` was introduced in 2026. Backfilling `"vi"` into all audit rows from 2020 makes history falsely claim the user always held that preference.

Honest options:
- Keep `NULL` for revisions prior to when the field existed.
- Use an explicit "unknown" state if the domain distinguishes it.
- Create a baseline revision.
- Store metadata indicating when the attribute began being tracked.

A schema migration can be technically valid yet corrupt data semantics if backfilled dishonestly.

## 8. Renaming, Removing, and Changing `@NotAudited`

When renaming a field:

```java
private String displayName;
```

to:

```java
private String legalName;
```

check:
- Is the live column renamed or copied/backfilled?
- Is the audit column renamed accordingly?
- Should historical rows preserve old values?
- Does the Envers naming strategy alter column names?
- Does code reading older revisions need compatibility mappings?

When removing `@Audited` or adding `@NotAudited`, Envers stops recording that field in future revisions, yet old audit columns/values do not vanish automatically. Dropping audit columns is a retention and compatibility decision, not just a Java refactor.

### 8.1. Changing Association Mapping Modes

If switching a relation from an audited target to:

```java
@Audited(targetAuditMode = RelationTargetAuditMode.NOT_AUDITED)
```

or vice versa, verify:
- Existing historical FK values.
- Whether target audit tables contain complete history.
- Whether hard-deleted targets can still resolve.
- Whether the Hibernate version alters semantics.
- Whether APIs returning historical graphs accept current target state.

A single annotation change can alter historical query outcomes without major DDL migrations.

## 9. Migrating Audit Strategies: Default vs. Validity

Envers has two common audit strategies:

- `DefaultAuditStrategy`: queries the effective version by start revision, typically searching for the highest revision not exceeding the target revision.
- `ValidityAuditStrategy`: also stores an end revision representing the effective interval of an audit row.

Illustration:

```text
Default:
  id=42, REV=1, status=NEW
  id=42, REV=8, status=PAID

Validity:
  id=42, REV=1, REVEND=8,  status=NEW
  id=42, REV=8, REVEND=NULL, status=PAID
```

Configure the audit strategy via Envers settings, e.g.:

```properties
org.hibernate.envers.audit_strategy=\
org.hibernate.envers.strategy.ValidityAuditStrategy
```

Class names and settings must match your Envers version.

### 9.1. Enabling Validity Requires New Schema

Audit tables must include the end-revision column per mapping/config, typically `REVEND`; if end-revision timestamps are enabled, `REVEND_TSTMP` may also be needed.

The migration must:
1. Add the column with a type matching the revision ID.
2. Create appropriate indexes if needed.
3. Define how prior validity intervals are backfilled.
4. Confirm each entity's latest row has a null end revision.
5. Test audit queries at revisions before and after the switch.

Flipping the property without migrating the schema causes SQL errors when Envers tries updating end revisions.

### 9.2. Backfilling REVEND Is Not Filling One Constant

For each entity identifier, audit rows must be ordered by `REV`; each row ends at the start revision of the next row per Validity strategy semantics.

Pseudo SQL:

```sql
-- Pseudocode: syntax differs by DBMS
UPDATE entity_AUD current_row
SET REVEND = (
    SELECT MIN(next_row.REV)
    FROM entity_AUD next_row
    WHERE next_row.id = current_row.id
      AND next_row.REV > current_row.REV
);
```

With composite IDs, the partition/group condition must include **all ID components**. If delete revisions or multiple audited tables/associations exist, backfills must follow exact audit strategy semantics and be tested on a data copy first.

Never run a generic update matching only `id` when an entity has a composite key.

### 9.3. Write Costs Differ

Default strategy normally inserts audit rows on entity changes. Validity strategy also updates the previous audit row to set `REVEND`. This increases write work, lock contention, and deadlock potential on frequently mutated entities.

Test concurrency and query plans before switching strategies for performance reasons.

## 10. Custom Revision Entities and Migrating REVINFO

Envers uses a default revision metadata entity/table. Applications can customize the revision entity to add actor, tenant, or correlation metadata.

Example:

```java
@Entity
@Table(name = "audit_revision")
@RevisionEntity(UserRevisionListener.class)
public class AuditRevision {

    @Id
    @GeneratedValue
    @RevisionNumber
    private int id;

    @RevisionTimestamp
    private long timestamp;

    private String actorReference;
    private String requestId;
}
```

Envers annotation imports must match the exact package/version. `UserRevisionListener` must implement the corresponding revision listener contract.

When switching from the default revision table to a custom one:
- Update revision entity mappings.
- Migrate to create the new table/columns.
- Ensure revision number type is compatible with `REV` in all audit tables.
- Create generators/sequences properly.
- Point foreign keys or revision lookups to the new table.
- Migrate existing revisions or preserve compatibility.

### 10.1. Do Not Arbitrarily Change Revision ID Type

If audit tables use `REV INTEGER` and a custom revision entity switches to `Long/BIGINT`, migrate all audit tables, sequences, and related foreign keys. Check overflow and database generator semantics.

Revision numbers are widely referenced keys; changing them affects the entire history.

### 10.2. Actor Metadata Must Have a Fallback

Background jobs, batch imports, and system operations have no logged-in user. Revision listeners should represent system/job actors explicitly rather than dereferencing a null request context.

Never write tokens or unnecessary PII into revision tables. Revision metadata is typically retained long-term and exposed across many audit queries.

## 11. Adding Modified Flags

Envers can store flags indicating which properties changed:

```java
@Audited(withModifiedFlag = true)
@Entity
public class Customer {
    @Id
    private Long id;
    private String displayName;
    private String status;
}
```

The audit table may include columns like:

```text
displayName
displayName_MOD
status
status_MOD
```

Suffix names are configurable. When enabling modified flags globally or per entity/property, migrations must add matching columns to the corresponding audit tables.

Test:
- Change `displayName`, verify flag accuracy.
- Change only `status`, verify the other flag.
- Leave fields unchanged, verify flag semantics.
- Test null-to-value and value-to-null.
- Test collection changes if relying on modified flags for collections.

Do not merely check the column exists; query revisions and confirm flag meanings are right.

## 12. Delete Revisions and `store_data_at_delete`

When an audited entity is deleted, Envers writes a DELETE (`DEL`) revision. A common setting:

```properties
org.hibernate.envers.store_data_at_delete=true
```

persists property values in the delete revision per Envers behavior.

Migrations/tests must check:
- Audit columns exist.
- Delete rows carry the right `REVTYPE`.
- Property values are null or retained per setting.
- Historical `AuditReader.find()` before/after delete.
- Associations pointing to deleted targets.
- Storage/PII implications.

Never assume deleting a live row means the audit row holds a full snapshot of the deleted entity; behavior depends on settings and version.

## 13. Audit Join Tables and Collection Tables

Mappings such as:
- `@ManyToMany`.
- `@ElementCollection`.
- Unidirectional `@OneToMany` with `@JoinColumn`.
- Embeddable collections.
- Secondary tables.

can require dedicated audit tables or audit join tables per Envers mappings.

Live table example:

```text
customer_roles
  customer_id
  role_id
```

Audit storage may look like:

```text
customer_roles_AUD
  customer_id
  role_id
  REV
  REVTYPE
```

Exact schema depends on association mapping, naming strategy, collection type, and Envers version.

### 13.1. Test Membership, Not Just Entity Fields

Scenario:
1. Create Customer and Role.
2. Assign Role A.
3. Commit and record revision.
4. Add Role B.
5. Commit and record revision.
6. Remove Role A from the collection.
7. Commit.
8. Load Customer at all three revisions and assert role ID sets.

Asserting only that `Customer_AUD` has rows without checking audit join tables can miss broken collection histories.

### 13.2. `@AuditJoinTable` Requires Matching Migrations

Certain unidirectional collection mappings need an audit join table. If customized via `@AuditJoinTable`, migrations must use the exact custom name and columns. Never confuse the audit join table with the live JPA `@JoinTable`.

## 14. Secondary Tables and Inheritance

When entities use:
- `@SecondaryTable`.
- `@Inheritance`.
- `@MappedSuperclass`.
- `@Embeddable`.
- Joined or table-per-class inheritance.

Envers schemas can be more complex than a simple `_AUD` table.

Tests must verify:
- Every live table has an appropriate audit representation.
- Corresponding PK columns are preserved.
- Inheritance discriminators/joins are handled cleanly.
- Audit queries on subclasses and base types return expected results.
- Migrations adding superclass/embeddable fields update all relevant audit tables.
- Shared audit columns are not dropped when only one subclass disables auditing.

Do not infer audit schemas solely from entity class names; use a generated reference schema and integration tests.

## 15. Composite Identifiers in Audit Schemas

An entity with:

```java
@EmbeddedId
private CustomerDocumentId id;
```

requires its audit table to carry all ID components plus revision:

```text
customer_document_AUD
  tenant_id
  customer_no
  document_no
  REV
  REVTYPE
  ...
```

Primary key typically matches:

```sql
PRIMARY KEY (
    tenant_id,
    customer_no,
    document_no,
    REV
)
```

Test:
- Two entities sharing one component while differing on another.
- Querying history using the full ID.
- Audit rows do not overwrite one another.
- Revision joins match properly.
- Validity backfills partition accurately across all composite ID columns.

Composite ID migrations often break when adding a key column only to the live table while forgetting `_AUD`, join tables, or indexes.

## 16. What Is a Dialect and What Does It Control?

A Hibernate `Dialect` describes how Hibernate speaks SQL to a database family. It affects:
- SQL syntax.
- Identity/sequence support.
- Limit/offset syntax.
- Locking clauses.
- Type mappings.
- Generated key retrieval.
- Functions/operators.
- DDL capabilities.
- Batch/returning behavior.
- Null ordering and certain query transformations.

A Dialect does not replace knowing the **specific DBMS product and version**. Databases in the same family across versions can support different features; extensions/plugins also alter capabilities.

### 16.1. Do Not Use H2 as a Proxy for All Dialects

H2 can run SQL resembling PostgreSQL/Oracle/MySQL, yet compatibility mode does not transform it into those databases.

Differences routinely surface in:
- UUID, JSON, ARRAY.
- Identity/sequence.
- Partial/functional indexes.
- Deferred constraints.
- Transactional DDL behavior.
- Locking/isolation.
- `RETURNING`.
- Timestamp/time zones.
- Quoted identifiers.
- Collation/case sensitivity.
- Generated columns.

Use Testcontainers with the exact DBMS for Dialect-dependent behaviors.

## 17. Selecting Dialect Based on the Runtime Database

Modern Hibernate normally infers the Dialect from JDBC metadata. When configuring manually, pick the class matching your DBMS/version and Hibernate release line.

Never copy an old Dialect class from Hibernate 5 into Hibernate 6/7 merely because the name looks similar. Several dialect-specific classes changed, became deprecated, or were consolidated across versions.

Startup tests should confirm:
- JDBC URL points to the right DBMS.
- Driver version is compatible.
- Hibernate detects the right Dialect.
- Database server version matches expectations.
- Migrations and schemas use the same database.
- No test profile overrides accidentally force another Dialect.

### 17.1. Do Not Assert Only the Dialect Name

Asserting the Dialect class name does not prove the DB server supports a given extension or feature. Verify real capabilities via DDL/queries against the running server version.

For example, PostgreSQL JSONB support depends on:
- PostgreSQL server version.
- JDBC driver.
- Hibernate JSON mapping.
- Schema column type.
- Migrations.
- Query operators/indexes.

## 18. Testing ID Generators per Dialect

DBMSs differ in:
- `IDENTITY`/auto-increment syntax.
- Sequence creation/next-value syntax.
- Pooled sequence allocation.
- Generated key retrieval.
- Batch insert support.
- Sequence caching and gaps.

A migration may create a sequence:

```sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1
    INCREMENT BY 50;
```

If mapped as:

```java
@SequenceGenerator(
    name = "orderSeq",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
```

then generator increments and optimizer assumptions must align.

Test on a real DBMS:
1. Persist multiple entities.
2. Flush/commit.
3. Confirm IDs are unique.
4. Restart EntityManagerFactory.
5. Persist more and confirm no collisions.
6. Use two concurrent transactions/instances if throughput matters.
7. Roll back and accept sequence gaps.

Never demand contiguous IDs since sequence caching/allocation/rollbacks naturally leave gaps.

## 19. UUID Types and Migrating Audit Columns

Java UUIDs can be stored via:
- Native UUID type.
- Binary representation.
- Character string.

Entity example:

```java
@Id
private UUID id;
```

Column types are chosen based on Hibernate version, Dialect, and mapping config. Live tables and audit tables must use compatible types.

Test:
- Insert UUID.
- Reload via `find`.
- Read historical revisions.
- Inspect schema metadata.
- Test indexes/PKs.
- Test native SQL bindings if used.
- Test migration upgrades from older types.

Never switch `CHAR(36)` to native UUID just by changing Java mappings; migrate data and update the audit schema simultaneously.

## 20. Booleans and DBMS-Dependent Converters

A Java boolean can map to:
- Native `BOOLEAN`.
- `BIT`.
- Numeric.
- `CHAR` via converter.

If an entity has:

```java
@Convert(converter = YesNoConverter.class)
private Boolean active;
```

the audit table must also store a converter-compatible representation. Migrations must add columns with the right SQL type/length and test `true`/`false`/null when nullable.

Never assume `BOOLEAN` is supported identically by every DBMS. Some systems use `NUMBER(1)` or `CHAR(1)`.

## 21. Decimal Precision and Scale in History

A property:

```java
@Column(precision = 19, scale = 4)
private BigDecimal amount;
```

needs an audit column with matching precision/scale. If the live table uses `NUMERIC(19,4)` while the audit table uses `NUMERIC(10,2)`, history may:
- Overflow.
- Round.
- Fail on audit row insert.
- Differ across DBMSs.

Test:
- Maximum domain boundary values.
- Maximum decimal places.
- Rounding policies.
- Null handling.
- Reloading historical values via `BigDecimal.compareTo` or assertions matching the scale contract.

Never use `double` to verify financial data.

## 22. Timestamps, Timezones, and Precision

Java types:
- `Instant`.
- `LocalDateTime`.
- `OffsetDateTime`.
- `ZonedDateTime`.

have distinct semantics. Dialects may map them to timestamp without time zone, timestamp with time zone, or another representation per Hibernate settings.

Envers revision timestamps also need checking:
- Millisecond/epoch unit semantics.
- DB column type.
- Timezone normalization.
- Precision (seconds/millis/micros).
- Clock source.
- DST boundaries.
- Serialization when reading revision metadata.

### 22.1. Test Round Trips, Not Just Column Types

Create a timestamp with a non-UTC offset, persist, commit, reload in a fresh context, and assert **instant semantics** if the domain requires instants. Do not compare `toString()` when format/offset representations differ for equivalent instants.

Test history:
1. Persist entity at a timestamp.
2. Update timestamp.
3. Read old revision.
4. Compare against expected DB round-trip values.

### 22.2. Envers Revision Timestamp Differs from Entity Timestamp

`@RevisionTimestamp` records when Envers created the revision. It does not automatically equal the entity's `createdAt` or `updatedAt`. Never swap the two fields in compliance reports if their semantics differ.

## 23. JSON, ARRAY, and Custom JDBC Types

Hibernate can support JSON mappings per version/Dialect, e.g.:

```java
@JdbcTypeCode(SqlTypes.JSON)
@Column(columnDefinition = "jsonb")
private Map<String, Object> metadata;
```

This illustrates a PostgreSQL-oriented mapping; `columnDefinition` and `SqlTypes.JSON` must match your DBMS/version.

Test:
- Live table column type.
- Audit table column type.
- Insert JSON object.
- Modify nested content.
- Commit and read old/new revisions.
- Query JSON operators if used by the app.
- GIN/functional indexes if needed.
- Migrations changing JSON shape.
- JSON null vs. SQL NULL semantics.

### 23.1. Do Not Test Only Serialize/Deserialize

Envers must store that type into the audit table. A custom type may work on the live entity yet fail when copying values into the audit entity/table.

Verify end-to-end through `AuditReader`, not merely Jackson unit tests.

### 23.2. ARRAY and Database-Specific Types

SQL ARRAY, enum types, spatial types, ranges, or vendor-specific types depend on Dialect, driver, and custom mappings. Testcontainers must run a real supporting DBMS; H2 compatibility mode does not prove production type behavior.

## 24. LOB, Binary, and Large Text in Audit Schemas

If an entity has:
- `@Lob byte[]`.
- `Blob`/`Clob`.
- Large text.
- Document content.

audit history can expand rapidly. Test:
- Live/audit column types.
- Streaming vs. eager materialization.
- JDBC driver limits.
- Transaction duration.
- Revision read behavior.
- Retention/partitioning.
- Storage duplication.

Do not assume Envers is an optimal file store. Usually audit metadata, content hashes/versions, and object storage references per design; file payloads need separate retention.

## 25. Identifier Quoting, Reserved Words, and Naming Strategies

Entity fields named `order`, `user`, or `group` can collide with DBMS reserved words. Generated names may need quoting.

Hibernate naming strategies can also transform:
- `purchaseOrder` into `purchase_order`.
- `REVTYPE` per configured audit naming.
- Join columns into different names.
- Schema/catalog names.

Hand-written migrations must match the exact names produced by physical naming strategies.

Tests should verify:
- Table/column names via JDBC metadata.
- Exact schema/catalog.
- Case sensitivity and quoted identifiers.
- Audit table/column naming.
- Index/constraint names within DBMS limits.

Never change naming strategies between releases without corresponding migrations.

## 26. Index and Constraint Name Length Limits

Some DBMSs cap identifier lengths. Hibernate-generated or migration-generated names can truncate and collide.

Use explicit, short, stable constraint/index names in migrations. Test on the exact DBMS:
- Actual index names.
- Constraint uniqueness.
- FK names.
- Schema diff post-migration.
- Zero collisions after truncation.

Never rely on randomly generated names if later migrations must drop/alter those constraints.

## 27. Partial Indexes, Functional Indexes, and Dialect-Specific DDL

PostgreSQL example:

```sql
CREATE INDEX idx_customer_aud_revision
ON customers_AUD (id, REV DESC);
```

Or partial index:

```sql
CREATE INDEX idx_orders_active_created
ON purchase_orders (tenant_id, created_at DESC, id DESC)
WHERE deleted = FALSE;
```

Some DBMSs support partial indexes, while others use filtered indexes or function-based indexes with different syntax.

Envers audit queries may need indexes on:
- Entity identifier.
- `REV`.
- `REVEND`.
- Association key columns.
- Tenant key if custom revision/audit models are tenant-scoped.

Never add indexes merely from an internet example; measure query plans on audit tables with production-scale cardinalities.

### 27.1. Audit Table Indexes Are Not Live Table Indexes

`AuditReader.find()` queries have different access patterns from current-entity queries. Audit tables grow many rows per ID. Index for actual query shapes rather than copying all live indexes onto `_AUD` mechanically.

## 28. Deferrable Constraints and Transaction Differences

PostgreSQL supports deferrable FK/unique constraints:

```sql
CONSTRAINT fk_order_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id)
DEFERRABLE INITIALLY DEFERRED
```

Some DBMSs lack identical semantics or syntax.

This affects:
- When errors surface (statement/flush/commit).
- Insert ordering within graphs.
- Migrations and data backfills.
- Integration test transaction outcomes.

Do not write portable tests assuming every DBMS checks FKs at the same point. If the application relies on deferred constraints, document that requirement in the DBMS support matrix.

## 29. Transactional DDL Behavior Differs

A migration containing:

```sql
ALTER TABLE ...
CREATE INDEX ...
UPDATE ...
```

can roll back atomically on one DBMS, while on another DBMS DDL statements implicitly commit or limit transactional DDL.

Flyway/Liquibase behave and configure differently across databases. A failed migration can leave partial DDL applied on DBMSs that do not roll back DDL as expected.

Test migrations:
- Succeeding on an empty database.
- Succeeding from an older schema version.
- Failure injection for complex migrations.
- Inspecting schema state after failure.
- Confirming retry/repair procedures per tool and DBMS.
- Never assuming all DDL rolls back like DML.

## 30. Partitioning Audit Tables

Audit tables can grow huge. Partitioning by revision/time can help, provided you test:
- Does the primary key include the partition key per DBMS requirements?
- Unique constraints on partitioned tables.
- Revision FKs.
- Envers-generated SQL.
- Do `AuditReader` query predicates trigger partition pruning?
- Does retention/dropping partitions break needed historical graphs?
- Local vs. global indexes per DBMS.

Do not partition `_AUD` just because it is big; benchmark and test Envers queries under the exact partition scheme.

## 31. Migrations Changing Entity Identifiers

Changing:
- `Long` to `UUID`.
- Single ID to composite ID.
- Composite key components.
- Column types/precision.
- PK/FK column names.

impacts:
- Live table PKs.
- Foreign keys.
- All audit tables of the entity.
- Audit join tables referencing the entity.
- Revision queries.
- Cache keys.
- External references.
- Import/export jobs.

Migrations must preserve history or clearly mark the start of a new history. Never drop/recreate an audit table just to let the new mapping boot.

## 32. Testing Migrations from Old Versions, Not Just Empty Databases

Two separate CI flows:

```text
Fresh install:
  Empty DB
    -> all migrations
    -> latest schema
    -> Hibernate validate
    -> ORM + Envers tests

Upgrade:
  DB at version N
    -> seed representative live/audit data
    -> migrate N to N+1
    -> Hibernate validate
    -> read old revisions
    -> write new revision
    -> verify constraints/data
```

Fresh installs catch issues in the full migration chain. Upgrade tests catch data loss or bad backfills on existing schemas.

A migration can pass on an empty DB yet fail when tables hold real rows, indexes, FKs, or audit history.

## 33. Preserving Historical Data During Migrations

An upgrade procedure:
1. Snapshot/back up a test database containing representative data.
2. Run the new migration.
3. Check row counts and key values.
4. Read several old revisions via `AuditReader`.
5. Make a new change via Hibernate.
6. Read the new revision.
7. Compare history before/after migration.
8. Check deleted entities and association history.
9. Verify audit strategy metadata.
10. Verify rollback/recovery plans.

Do not merely assert `SELECT COUNT(*)` on `_AUD` stayed unchanged. A valid migration can add metadata/columns; what matters is preserving historical semantics.

## 34. Testing `REVINFO` and Revision Sequences

When using a custom revision entity or changing generators:
- Insert multiple revisions.
- Check revision number uniqueness.
- Check timestamps.
- Check actor/request metadata.
- Restart factory/process.
- Run two transactions creating revisions concurrently.
- Confirm zero duplicate revision IDs.
- Check revision FKs from multiple audit tables.

Do not require contiguous revision numbers. Sequence gaps from rollbacks/concurrency/allocation are normal.

### 34.1. One Revision Does Not Equal One Entity

A single transaction modifying multiple audited entities can share one revision. Tests must verify transaction-level grouping rather than asserting each entity receives its own revision number.

## 35. Testing Envers History with `AuditReader`

Example:

```java
AuditReader reader =
    AuditReaderFactory.get(entityManager);

List<Number> revisions =
    reader.getRevisions(PurchaseOrder.class, orderId);

PurchaseOrder atCreation =
    reader.find(
        PurchaseOrder.class,
        orderId,
        revisions.get(0)
    );
```

Test:
1. Persist entity and commit.
2. Update a field and commit.
3. Delete entity and commit.
4. Retrieve revisions.
5. Assert matching revision counts/types.
6. Read historical snapshots before/after updates.
7. Read state prior to delete.
8. Check behavior at/after delete per API semantics.

Use a fresh EntityManager after each transaction so L1 state never interferes with historical reads.

### 35.1. Test the Exact Revision Type

Use `forRevisionsOfEntity()` to fetch the entity snapshot, revision entity, and `RevisionType` when needed. Never hard-code integer revision-type codes into tests when the API enum exists.

## 36. Testing Audit Row Rollbacks

An important test:

```java
tx.begin();

PurchaseOrder order = new PurchaseOrder(...);
em.persist(order);
em.flush();

tx.rollback();
```

Afterward:
- Live Order row does not exist.
- Audit row from the rolled-back transaction does not exist.
- Revision metadata created in that transaction did not commit in the same DB transaction either.
- Sequence/revision IDs may have gaps.

If audit data remains, inspect:
- Does Envers share the same datasource/transaction?
- Does a custom listener write audits on a separate transaction?
- Is there an independent trigger or CDC?
- Is there an independent outbox/event consumer?

## 37. Testing That Bulk DML and Native SQL Bypass Envers Lifecycle

Example:

```java
em.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.status = :oldStatus
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("oldStatus", OrderStatus.DRAFT)
    .executeUpdate();
```

Bulk JPQL/HQL and native SQL do not walk row-by-row through the managed entity lifecycle like loading entities and mutating fields. Consequently, Envers does not automatically create full per-entity revisions for those writes.

Tests should confirm this behavior in the current design, or prove another audit mechanism covers bulk writers.

Never run a bulk UPDATE in a migration expecting Envers to record per-row history; migration DDL/DML normally runs outside the ORM.

## 38. Testing Association Targets and Historical Graphs

With audited relationships:
- Create owner and target.
- Commit.
- Change target association.
- Update target fields.
- Commit steps separately.
- Read owner at each revision.
- Assert FKs and target snapshots match `RelationTargetAuditMode`.

With `NOT_AUDITED` targets:
- Confirm owner association is stored per audit mapping.
- Modify the target live row.
- Read historical owner.
- Confirm current target aligns with chosen semantics.
- Delete target and test missing-target behavior.

When upgrading Hibernate, pay special attention to version-specific changes in `NOT_AUDITED` target mode.

## 39. Testing Envers Migrations When Adding Collection Auditing

If adding:

```java
@OneToMany(mappedBy = "order")
@Audited
private List<OrderLine> lines;
```

migrations may require corresponding audit tables/association metadata.

Test:
1. Migrate schema.
2. Persist Order + Line.
3. Commit.
4. Add new Line, commit.
5. Remove Line, commit.
6. Read collection across revisions.
7. Assert membership.
8. Check composite PK/indexes/FKs on the audit collection table.
9. Test `orphanRemoval` and cascades separately.
10. Confirm native/bulk collection changes have distinct semantics.

Do not check only that the parent's `_AUD` table exists.

## 40. Testcontainers with the Exact Production DBMS

PostgreSQL example:

```java
@Testcontainers
@SpringBootTest
class EnversMigrationIT {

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

This is a skeleton; real dependencies, imports, migrations, and application configs are needed.

Benefits:
- Runs real migrations.
- Uses real PostgreSQL dialect/driver.
- Checks sequences, UUIDs, JSONB, partial indexes, constraints.
- Executes Envers audit queries on the exact DBMS.
- Catches SQL differences from H2.

Pin image versions/digests per CI policy. Never use `latest` for an integration suite requiring reproducibility.

## 41. Testing Multiple Dialects Using a Test Matrix

If the application officially supports multiple DBMSs, each dialect needs its own test suite:

| Capability | PostgreSQL | MySQL | Oracle | SQL Server |
| --- | --- | --- | --- | --- |
| Sequence/identity | Per version/config | Auto-increment and sequences per version | Identity/sequence | Identity/sequence |
| Partial/filtered index | Partial index | Different support | Function-based/conditional pattern | Filtered index |
| JSON | JSON/JSONB | JSON | JSON types per version | JSON support per version |
| Boolean | Native boolean | Type depends on DB/version | Usually numeric/char mapping | BIT |
| Deferred FK | Yes | Differs/limited | Own semantics | Differs |
| DDL transactions | Limited per statement | Many DDL implicitly commit | Different DDL transactions | Transactional DDL with caveats |
| UUID | Native UUID | Binary/char/native per version | Raw/char mapping | Uniqueidentifier |

This table is directional, not a substitute for checking exact versions. DBMSs alter capabilities across major releases.

### 41.1. Never Simulate Multiple Dialects on H2 Alone

Running Hibernate with different Dialect classes while the JDBC URL stays H2 does not prove database compatibility. The driver, SQL parser, server functions, constraints, and DDL remain H2.

Run real containers/instances for each supported DBMS.

## 42. Inspecting Schemas with JDBC Metadata

JDBC `DatabaseMetaData` can verify:
- Tables.
- Columns.
- Types.
- Primary keys.
- Imported/exported keys.
- Index metadata (detail varies by driver).

Example:

```java
DatabaseMetaData meta =
    connection.getMetaData();

try (ResultSet columns = meta.getColumns(
        connection.getCatalog(),
        schemaName,
        "purchase_orders_AUD",
        null
)) {
    while (columns.next()) {
        String columnName = columns.getString("COLUMN_NAME");
        int sqlType = columns.getInt("DATA_TYPE");
        String typeName = columns.getString("TYPE_NAME");
        int precision = columns.getInt("COLUMN_SIZE");
        int scale = columns.getInt("DECIMAL_DIGITS");
    }
}
```

Table/schema names and casing depend on driver/DBMS. JDBC metadata may normalize names; tests should follow the database's casing rules.

### 42.1. Catalog Queries for Specific Invariants

On PostgreSQL, query `pg_catalog`/`information_schema` to verify:
- Partial index predicates.
- Constraint deferrability.
- Partitioning.
- Index methods.
- Native column types.
- Sequence increments/caches.
- FK definitions.

These assertions are DB-specific and belong in corresponding test modules without pretending to be portable.

## 43. Testing Query Plans for Historical Reads

Some Envers queries grow expensive as audit tables expand.

Measure:
- `AuditReader.find()` by entity ID/revision.
- `getRevisions()`.
- `forRevisionsOfEntity()` with filters.
- Association traversal.
- Collection history.
- Validity strategy queries.
- Historical queries over composite IDs.

On PostgreSQL, run `EXPLAIN (ANALYZE, BUFFERS)` on equivalent SQL to inspect index usage, rows scanned, sorts, and buffer reads.

Do not assert full plan text in ordinary tests because plans vary with statistics/versions. Instead, maintain benchmark/performance tests with thresholds and stable datasets, while functional tests verify correctness.

## 44. Testing Concurrent Revisions and Locking

Two transactions mutating an audited entity concurrently can:
- Compete on optimistic versions.
- Create revisions in differing commit/ID-allocation orders.
- Update `REVEND` under Validity strategy.
- Contend on the revision sequence/table.
- Hit deadlocks when updating multiple entities in different orders.

Test:
1. Use two EntityManagers/connections.
2. Load the same entity/version.
3. Update from both.
4. Synchronize with a barrier.
5. Commit one transaction.
6. Verify the other transaction per optimistic locking policy.
7. Read revisions afterward.
8. Confirm historical ordering and validity ranges do not overlap improperly.

Never assert revision numbers must rise in thread-start order; transaction concurrency and sequence allocation can alter that order.

## 45. Testing Migrations When Changing Audit Strategy or Hibernate Version

Upgrade workflow:
1. Build a database fixture from the old schema/Envers version.
2. Seed entity revisions, deletes, collections, and composite IDs.
3. Back up/dump the fixture.
4. Run new migrations.
5. Upgrade Hibernate/Envers dependencies.
6. Bootstrap with the right Dialect.
7. Read old revisions.
8. Create a new revision.
9. Read both new and old revisions.
10. Inspect strategy-specific columns/indexes.
11. Inspect custom revision entities.
12. Run concurrency/rollback tests.

When switching from Default to Validity strategy, migrations must backfill end-revision metadata. Even for patch upgrades without schema changes, keep a smoke suite for Envers bootstrap and historical queries.

## 46. Migration Ordering and Rolling Deployments

During rolling deployments, old and new application versions can run concurrently for a window. Migrations must stay compatible with both when required by the deploy strategy.

An expand-contract pattern:
1. Add new audit columns/tables compatible with the old version.
2. Deploy the new application version able to write the new schema.
3. Backfill data if needed.
4. Confirm all instances upgraded.
5. Switch reads to new fields.
6. Drop old columns only after a safe window.

With Envers, check audit tables too. An old application may choke on new columns/mappings if schema changes break compatibility. Never drop audit columns while older binaries remain active.

### 46.1. Revision Schemas Are Shared Contracts

If multiple services/modules share a custom revision entity, column-type/table-name changes must deploy cohesively. One service writing revisions with a new schema while another reads with an old schema can fail even when each module builds cleanly in isolation.

## 47. Migration Failures and Recovery

A migration can fail midway through:
- `ALTER TABLE`.
- Backfilling audit columns.
- Creating indexes.
- Adding FKs.
- Updating revision metadata.

Recovery depends on the DBMS and migration tool:
- Transactional migrations can roll back.
- Certain DDL commits independently.
- Concurrent index creation may require manual cleanup.
- Flyway may need `repair` after manual inspection; never run repair blindly just to clear failed status.
- Liquibase has its own changelog/checksum semantics.

Test failure paths on a disposable database:
1. Create fixture.
2. Insert data triggering migration failure.
3. Run migration.
4. Inspect leftover schema state.
5. Execute recovery per runbook.
6. Re-run migration or forward-fix.
7. Confirm zero historical data loss.

## 48. Checking Migration Data, Not Just DDL

A migration can create valid columns yet backfill improperly:
- Assigning the same revision to unrelated changes.
- Setting wrong `REVEND`.
- Swapping tenant IDs.
- Formatting UUIDs incorrectly.
- Truncating decimal precision.
- Shifting timezones/offsets.
- Dropping audit rows for composite IDs.
- Creating duplicate revision metadata.
- Losing `REVTYPE=DEL` rows.

Use representative fixtures and assert business semantics. Row counts are partial evidence, not complete proof.

## 49. Testing Custom Types/Converters in Envers

If an entity uses:
- `AttributeConverter`.
- `@Enumerated`.
- `@JdbcTypeCode`.
- Custom `UserType`/`JavaType`/`JdbcType`.
- JSON/ARRAY/spatial types.

test all of:
1. Live insert/update.
2. Audit row insert/update.
3. Historical reads.
4. Null handling.
5. Schema column types.
6. Migrations from old types.
7. Queries/filters if the type appears in predicates.
8. Alternate DBMSs/dialects if supported.

A converter working on the live entity does not prove the audit table has the right type/column or that Envers hydrates historical values cleanly.

## 50. Test Dialect Capabilities by Feature, Not by Name

Instead of merely asking "are we using PostgreSQL Dialect?", write feature tests:
- Does sequence allocation work?
- Do insert returning/generated keys work?
- Do JSON types round-trip cleanly?
- Are partial unique indexes created?
- Do lock clauses execute?
- Are deferred constraints checked at the right time?
- Do batch inserts work effectively?
- Is timestamp precision preserved?
- Do audit queries emit valid SQL?
- Can DDL migrations run transactionally?

A DBMS may have the right Dialect class yet lack the expected capability in a given server version/extension/driver.

## 51. Troubleshooting: Migrations, Envers, and Dialects

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Hibernate reports missing `_AUD` table | Migration omitted audit table | Write migration matching mapping/Envers reference schema |
| Live insert succeeds yet audit insert fails | Audit column/type/constraint mismatch | Diff live and audit mappings |
| `REV` FK fails | Wrong revision table/ID type/generator | Inspect custom revision entity and DDL |
| Validity strategy fails missing `REVEND` | Switched strategy without migrating | Add/backfill end-revision metadata |
| Historical queries return wrong data post-migration | Bad backfill or strategy semantics | Compare fixture revisions before/after |
| `REVTYPE` mapping error | Incompatible column type/metadata | Match schema to Envers version |
| Composite ID audit rows overwrite each other | Audit PK omitted ID component | Fix composite PK and migrate data |
| Collection history empty | Missing audit join/collection table | Check mapping and membership tests |
| Hibernate validate passes yet index missing | Validator does not check all indexes | JDBC metadata/catalog assertions |
| H2 passes, PostgreSQL fails | SQL/type/constraint/Dialect differences | PostgreSQL Testcontainers |
| UUID audit insert fails | Live/AUD SQL types differ | Align UUID mappings and migrations |
| Live JSON works yet Envers fails | Incompatible audit column/custom type | Test historical JSON round trip |
| Historical timestamps shifted | Different precision/timezone mappings | Test Instant semantics and column types |
| Duplicate sequences after restart | Increment/allocation mismatch | Align generator DDL and Hibernate config |
| Constraint name truncated/collided | DBMS identifier length limits | Use short, explicit index/constraint names |
| Failed migration leaves partial DDL | DBMS does not roll back DDL as assumed | Recovery runbook and failure-path tests |
| Upgrade loses history | Dropped/recreated audit table or bad backfill | Fixture upgrade tests, backups, forward migrations |
| Non-contiguous revision IDs | Sequence gaps/rollbacks/concurrency | Do not demand contiguous IDs |
| Custom revision listener gets null actor | Background thread lacks request context | Provide explicit system/job actor fallback |
| Audit rows grow too fast | Overly broad audit scope/collection churn | Review retention, indexes, and partitioning |
| Slow Envers queries | Missing indexes on ID/`REV`/`REVEND` | `EXPLAIN` on representative audit data |
| Native bulk update creates no revisions | Bypasses entity lifecycle | Dedicated audit path or forbid bulk writes |
| Target association unreadable | Missing target row/history/target mode | Test relation semantics and retention |
| New schema breaks old app | Breaking migration during rolling deploy | Expand-contract and cross-version compatibility |
| Migration checksum mismatch | Edited already-applied migration file | Forward-fix; never edit applied migration history |
| Flaky revision order test | Asserting thread-start order rather than DB outcome | Assert transaction/revision semantics without assuming scheduling |

## 52. CI Workflow for Envers and Dialects

A test pipeline can be structured as:

```text
Build dependency graph
        |
        v
Start DBMS container (pinned version)
        |
        v
Run Flyway/Liquibase from empty schema
        |
        v
Hibernate + Envers bootstrap (ddl-auto=validate)
        |
        v
Schema metadata assertions
        |
        v
Entity + revision CRUD tests
        |
        v
Association/collection history tests
        |
        v
Migration upgrade tests from previous version
        |
        v
Rollback/concurrency/deferred constraint tests
        |
        v
Optional query-plan/performance suite
```

When supporting multiple DBMSs, repeat the pipeline per supported DBMS/version. Separate functional matrix tests from performance suites so everyday CI stays fast.

### 52.1. Separate Fresh-Install and Upgrade Suites

- Fresh-install verifies the full migration chain.
- Upgrade suite starts from an old schema holding representative data.
- Hibernate validate checks mapping compatibility.
- Envers historical reads verify old audit data.
- Write tests create new revisions proving the system keeps working.

Never replace an upgrade suite with a test rebuilding schemas from scratch every time.

## 53. Pre-Release Checklist for Envers Migrations

- [ ] Hibernate core and Envers versions are compatible.
- [ ] Dialect and JDBC driver match deployment environment.
- [ ] Migrations create/update all needed `_AUD` tables.
- [ ] Revision table and generator are compatible.
- [ ] Composite audit primary keys include all components.
- [ ] `REVTYPE`, `REV`, and `REVEND` have exact types.
- [ ] Modified flag columns exist if enabled.
- [ ] Collection/audit join tables are updated.
- [ ] Custom revision entity metadata is migrated.
- [ ] Decimal, UUID, JSON, timestamp, and converter types round-trip properly.
- [ ] Index/constraint names are valid on the DBMS.
- [ ] Historical data is backfilled honestly.
- [ ] Default/Validity strategy migrations are tested.
- [ ] Bulk/native write paths have explicit audit policies.
- [ ] Fresh-install and upgrade-from-previous tests pass.
- [ ] Rollback/concurrency tests pass on a real DBMS.
- [ ] Old/new application compatibility is evaluated for rolling deploys.
- [ ] Retention/PII policies for audit data are defined.
- [ ] Backup/recovery procedures are executable.

## 54. Scenario Exercises

### Exercise 1 — Enabling Envers

`@Audited` is added to a new entity, yet the migration only creates the live table. What happens?

**Answer:** Envers needs the matching audit schema/revision metadata; writes can fail due to missing audit or revision tables.

### Exercise 2 — Adding a Property

`preferredLanguage` is added to an audited entity. Is altering only the live table enough?

**Answer:** No. The audit table also needs a matching column, and you must decide whether older historical values stay unknown/null or come from a reliable backfill source.

### Exercise 3 — Backfill

A migration fills `"vi"` into all audit rows from 2020 even though the field appeared in 2026. What is wrong?

**Answer:** It fabricates historical values, distorting the meaning of revision history.

### Exercise 4 — Validity Strategy

Setting switched to `ValidityAuditStrategy`, yet the audit table lacks `REVEND`. Outcome?

**Answer:** Envers can emit SQL referencing a non-existent column; migrations and appropriate backfills are needed before enabling.

### Exercise 5 — Composite ID

An audited entity has ID `(tenantId, documentNo)` yet `_AUD` PK only has `(documentNo, REV)`. Risk?

**Answer:** Entities across different tenants can collide on the audit key; the PK must contain all ID components plus revision.

### Exercise 6 — Custom Revision Entity

Revision number changes from Integer to Long, yet only `REVINFO` is altered. Enough?

**Answer:** No. All audit tables, FKs, sequences/generators, and revision ID mappings must stay compatible.

### Exercise 7 — Modified Flags

`withModifiedFlag=true` enabled yet migrations missed `_MOD` columns. What must be tested?

**Answer:** Create/update entities, verify schemas and modified flags via historical queries.

### Exercise 8 — Delete Snapshot

An entity is deleted and the DEL audit row lacks expected fields. Which setting needs checking?

**Answer:** `org.hibernate.envers.store_data_at_delete` along with your Envers version's semantics.

### Exercise 9 — H2 Compatibility

Integration tests pass on H2 PostgreSQL mode yet production PostgreSQL fails on a partial index. Why?

**Answer:** Compatibility mode does not turn H2 into PostgreSQL; run a real DBMS container.

### Exercise 10 — UUID

Live UUID column is native UUID, audit column is VARCHAR. What can fail?

**Answer:** JDBC binding/hydration type mismatches or historical insert/read failures; align types and test round trips.

### Exercise 11 — JSON

A custom JSON mapping persists the entity yet `AuditReader` fails on read. Where to inspect?

**Answer:** Envers audit column type, custom JDBC type/converter, and historical round trips—not just live serialization.

### Exercise 12 — Sequence Allocation

Mapping has `allocationSize=50`, while migration creates a sequence incrementing by 1 under an optimizer expecting a matching increment. Risk?

**Answer:** Generator mismatches can cause warnings/errors or wrong allocation behavior; align DDL and Hibernate optimizers.

### Exercise 13 — Revision Gaps

Revision numbers have gaps after a rollback. Was audit data lost?

**Answer:** Not necessarily; sequence values may not roll back. Verify committed revision rows and history instead of demanding contiguous IDs.

### Exercise 14 — Bulk Updates

A Flyway migration updates 1 million live rows. Does Envers automatically create 1 million revisions?

**Answer:** No. Migration SQL bypasses Hibernate's per-entity lifecycle; if history is needed, design explicit backfill/auditing separately.

### Exercise 15 — Migration Upgrade

A migration passes on an empty DB yet fails when upgrading an older schema containing audit data. Which test is missing?

**Answer:** An upgrade-from-previous fixture test with real live/audit data and historical reads.

### Exercise 16 — DDL Rollback

A migration creates an index concurrently and fails at a later step. Can you assume the entire migration rolled back?

**Answer:** No. DDL transaction semantics depend on DBMS/statement; inspect schema state and execute recovery procedures.

### Exercise 17 — Revision Listener

A batch job creates a revision yet actor metadata is null. Fix?

**Answer:** Provide an explicit system/job actor fallback instead of relying on HTTP request context.

### Exercise 18 — Slow Audit Queries

`AuditReader.find()` is slow across millions of revisions. What should you do?

**Answer:** Inspect query plans and indexes on entity ID/`REV`/`REVEND`/association keys; benchmark with representative data.

### Exercise 19 — Right Dialect Class

Hibernate uses PostgreSQL Dialect yet the DB server lacks a JSON/index extension required by migrations. Why can't Dialect save it?

**Answer:** Dialects do not install extensions or guarantee server capabilities; test features against the real DBMS version.

### Exercise 20 — Changing `@NotAudited`

Auditing is turned off for a field today. Do older audit rows automatically delete that field's data?

**Answer:** No. Annotations govern future mapping/audit behavior; existing historical data requires separate retention/migration decisions.

## 55. Official References

- [Hibernate ORM User Guide — Envers](https://docs.hibernate.org/orm/7.2/userguide/html_single/#envers): audit model, revision entities, audit strategies, relation/collection mappings, and settings.
- [Hibernate Envers project documentation](https://hibernate.org/orm/envers/): module overview and version alignment.
- [Hibernate ORM Javadocs — `Audited`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/envers/Audited.html): audit annotations and target audit modes.
- [Hibernate ORM Javadocs — `AuditTable`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/envers/AuditTable.html): audit table naming.
- [Hibernate ORM Javadocs — `RevisionEntity`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/envers/RevisionEntity.html): custom revision entities.
- [Hibernate ORM Javadocs — `RevisionNumber`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/envers/RevisionNumber.html): revision identifiers.
- [Hibernate ORM Javadocs — `RevisionTimestamp`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/envers/RevisionTimestamp.html): revision timestamps.
- [Hibernate ORM Javadocs — `ValidityAuditStrategy`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/envers/strategy/ValidityAuditStrategy.html): validity strategy behavior.
- [Hibernate ORM Javadocs — `EnversSettings`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/envers/configuration/EnversSettings.html): Envers configuration settings.
- [Hibernate ORM User Guide — Dialects and database-specific features](https://docs.hibernate.org/orm/7.2/userguide/html_single/): identifier generation, SQL types, locking, functions, and database interaction.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): entity mappings, identifiers, converters, transactions, and persistence semantics.
- [Flyway documentation — Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations): versioned migrations, validation, and execution model.
- [Liquibase documentation — Changesets](https://docs.liquibase.com/concepts/changelogs/changeset.html): changeset identity, execution, and rollback concepts.
- [Testcontainers Java — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL integration test containers.
- [PostgreSQL Documentation — Data Types](https://www.postgresql.org/docs/current/datatype.html): native types and precision.
- [PostgreSQL Documentation — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary, unique, foreign key, and check constraints.
- [PostgreSQL Documentation — Indexes](https://www.postgresql.org/docs/current/indexes.html): index types, expressions, and partial indexes.
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction snapshots and concurrency.
- [PostgreSQL Documentation — DDL](https://www.postgresql.org/docs/current/ddl.html): schema changes and database object definitions.

**Version note:** Envers schemas, audit strategies, revision metadata, Dialect classes, type mappings, and SQL generation can vary across Hibernate major/minor versions. DDL snippets are illustrative only; match your project's exact Hibernate/Envers version, JDBC driver, database server version, naming strategy, and migration tool. Features like JSONB, partial indexes, deferrable constraints, and transactional DDL in examples are DBMS-specific and must not be assumed from a Dialect name alone.

## Conclusion

Testing migrations and Envers must verify **both the current schema and the ability to read pre-existing history**. When mappings change, update live tables, audit tables, revision metadata, collection/join tables, keys, and indexes accordingly; when changing audit strategies, migrate historical data rather than flipping a property alone. Above all, never backfill historical values the system never knew.

Dialects translate SQL and type behaviors, yet do not replace testing on the real DBMS/version. Run production migrations inside Testcontainers, bootstrap Hibernate/Envers with `ddl-auto=validate`, verify metadata/constraints, write and read revisions via `AuditReader`, and run upgrade tests from older schemas containing data. If the application supports multiple databases, each database needs dedicated capability tests for sequences, types, indexes, constraints, locking, and DDL.

A migration is trustworthy only when it upgrades the schema cleanly, preserves prior historical meaning, and lets Hibernate/Envers keep writing and querying accurately against the real deployed database.
