# Auditing Identifier Generation Strategies, Sequences, and Naming Strategies in Hibernate ORM

## 1. Why Can Upgrading Hibernate Expose Identifier and Database Naming Bugs?

An entity uses an auto-incrementing primary key:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;
}
~~~

The application runs for years on PostgreSQL. Upon upgrading Spring Boot/Hibernate, the test environment creates a new sequence with a different name; meanwhile, the production environment already has an old sequence whose increment/allocation size differs from the entity configuration. A migration fails to synchronize sequence state, so the next `INSERT` hits an existing primary key.

Another issue: an entity declares `purchaseOrder`, `createdAt`, while the production schema uses `purchase_order`, `created_at`. After changing Spring Boot or the naming strategy, Hibernate may look up different names, generate different DDL, or fail to validate the old schema.

These errors usually do not live inside business methods. They emerge at the boundary between:

- JPA/Hibernate identifier generation strategies.
- Database `IDENTITY`, `SEQUENCE`, `TABLE`, or `UUID` mechanisms.
- Optimizers and allocation sizes Hibernate uses to reduce sequence calls.
- Logical generator names in mappings.
- Physical sequence/table names in the database.
- Implicit naming strategies and physical naming strategies.
- Existing schemas/migrations from earlier application versions.

When upgrading, treat these elements as a data compatibility contract. **Do not change a generator or naming strategy just because a new configuration looks cleaner**; you must know the old schema, legacy data, and every writer using each sequence/table.

### Learning Outcomes

After this lesson, you can:

1. Distinguish entity identifiers from business keys and public identifiers.
2. Compare `IDENTITY`, `SEQUENCE`, `TABLE`, `UUID`, and assigned identifiers.
3. Understand how `allocationSize`, sequence increment, and Hibernate optimizers relate.
4. Recognize sequence gaps and why sequences should not be used for gapless business numbers.
5. Audit `GenerationType.AUTO` when dialects or Hibernate versions change.
6. Distinguish generator names, database sequence names, and physical identifiers.
7. Understand the roles of implicit and physical naming strategies.
8. Audit quoted identifiers, case folding, schema/catalog, and reserved words.
9. Plan safe migrations when changing generators, sequences, or naming strategies.
10. Verify generated IDs, sequence state, and actual SQL independently against the database.
11. Use Testcontainers to test against the exact production database.
12. Build upgrade tests that detect schema drift before deployment.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Boot 3.x, Spring Data JPA, and PostgreSQL. Certain generator/naming details vary by Hibernate version and dialect; when upgrading, verify against the exact target version rather than assuming every version shares the same defaults.

## 2. Identifier, Business Key, and Public ID Are Three Different Concepts

An `Order` table may have:

| Field | Purpose | Example |
|---|---|---|
| Primary key | Identifies the row/entity in the database | `id = 901` |
| Business key | Business code recognized by users | `SO-2026-00042` |
| Public identifier | ID exposed in APIs, hard to guess or externally stable | UUID |
| Organization scope | Data ownership namespace | `organization_id = 7` |

### 2.1. Primary Keys Should Be Stable

An entity's ID normally does not change over the row's lifetime. It is referenced by foreign keys, the persistence context, caches, and internal integrations.

### 2.2. Business Keys Have Their Own Rules

An invoice number or order code may need to be:

- Unique per organization.
- Unique per fiscal year.
- Prefixed by store.
- Mutable during legacy data fixes.
- Subject to legal sequencing requirements.

Do not assume `@GeneratedValue` on a primary key also serves as a business-number generator.

### 2.3. UUIDs Do Not Automatically Protect Authorization

An unpredictable UUID can be useful as a public ID, yet the server must still verify the user is authorized to access the row. An identifier strategy does not replace tenant/organization authorization.

### 2.4. Do Not Use MAX(id) + 1

~~~sql
SELECT MAX(id) + 1 FROM purchase_orders;
~~~

is not a safe generator. Two transactions can read the same `MAX` and pick the same ID; concurrency will cause duplicates or races. Use identity/sequences, UUIDs, or a purpose-built numbering mechanism with locking/atomic updates.

## 3. Jakarta Persistence ID Generation Strategies

JPA provides the main `GenerationType` values:

| Strategy | Mechanism | Suitable when |
|---|---|---|
| `IDENTITY` | Database generates ID on `INSERT` via identity/auto-increment column | DB supports identity; direct generated key needed |
| `SEQUENCE` | Obtains ID from database sequence before/independently of `INSERT` | DB has sequences; allocation/batching optimization needed |
| `TABLE` | Uses a table to store/allocate identifier values | Table-based generator needed or DB lacks suitable sequence/identity |
| `UUID` | Generates UUID per provider/JPA support | Distributed IDs wanted without round trips for numeric keys |
| `AUTO` | Provider selects strategy by ID type/dialect/provider | Wanting provider choice and accepting version/dialect coupling |

Jakarta Persistence 3.1 added `GenerationType.UUID`; older projects or providers may not support this annotation/enum value. Hibernate also has its own generator extensions. Check the actual Jakarta Persistence and Hibernate versions.

### 3.1. AUTO Is Not a Fixed Database Contract

`AUTO` asks the provider to choose a strategy. The result can depend on:

- Java type of the identifier.
- Database dialect.
- Database sequence/identity capabilities.
- Hibernate version.
- Generator/naming configuration.

If the production schema requires a specific sequence name and allocation size, declaring `SEQUENCE` explicitly is usually easier to control than `AUTO`.

### 3.2. Do Not Assume AUTO Always Means IDENTITY

An application moving from H2 to PostgreSQL may see different DDL/generators even though entity annotations did not change. Always inspect the actual SQL, schema, and generator for each database.

### 3.3. AUTO Can Be Handy for Demos, but Upgrades Require Verification

When changing Hibernate versions, do not just run unit tests and deploy. Inspect DDL, sequence names, optimizers, generated values, and the migration path on the production database.

## 4. IDENTITY: Database Generates the ID on INSERT

Mapping:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
}
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(50) NOT NULL
);
~~~

The database generates the value on `INSERT`; the JDBC driver/Hibernate retrieves the generated key and assigns it back to the entity.

### 4.1. Advantages

- Simple mapping.
- Database manages ID allocation.
- No separate sequence declaration required on the entity.
- Easy compatibility with existing auto-increment/identity schemas when mapped properly.

### 4.2. Costs

- Hibernate often must execute `INSERT` early to obtain the ID.
- Can limit JDBC `INSERT` batching for entities using `IDENTITY`.
- No pre-allocated ID range before `INSERT`.
- DDL/identity syntax behavior is database-dependent.

### 4.3. Identity and Flush Timing

With `IDENTITY`, Hibernate usually needs to `INSERT` to get the generated ID. Therefore SQL may be emitted earlier than with other generators. Do not rely on the assumption "persist never sends SQL until commit".

### 4.4. JDBC Batching

`hibernate.jdbc.batch_size` is helpful for multiple `INSERT`/`UPDATE` statements where supported. However, `IDENTITY` generation typically prevents Hibernate from batching `INSERT`s in the usual way because each `INSERT` needs its generated key. For high write throughput, compare `SEQUENCE` with a pooled optimizer on databases that support sequences.

### 4.5. Identity Does Not Guarantee Contiguous IDs

Rollbacks, concurrent inserts, and engine implementations can create gaps. Do not assert contiguous IDs `1, 2, 3` in tests.

## 5. SEQUENCE: Obtaining IDs from a Database Sequence

Mapping:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_id_gen"
    )
    @SequenceGenerator(
        name = "purchase_order_id_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    private Long id;
}
~~~

Database sequence:

~~~sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1
    INCREMENT BY 50;
~~~

Actual DDL must match the optimizer strategy and Hibernate version. The example above illustrates an allocation block of 50; do not copy `INCREMENT BY 50` if the provider/generator is configured differently.

### 5.1. Generator Name Differs from sequenceName

In:

~~~java
@SequenceGenerator(
    name = "purchase_order_id_gen",
    sequenceName = "purchase_order_seq"
)
~~~

- `name`: logical generator name referenced by `@GeneratedValue(generator=...)`.
- `sequenceName`: database sequence name used by the generator.

These two names do not have to match. `name` belongs to JPA metadata; `sequenceName` is a database object name, which may also be affected by schema/catalog and naming rules/provider.

### 5.2. Sequences Allocate IDs Before INSERT

Hibernate can call `nextval` before inserting the row. The entity can receive its ID before flush, depending on the generator/optimizer.

### 5.3. Benefits

- Can pre-allocate IDs and group `INSERT`s via JDBC batching where supported.
- Supports allocation/optimizers to reduce sequence calls.
- Decouples ID allocation from the `INSERT` operation.
- Fits databases such as PostgreSQL, Oracle, and other sequence-capable systems.

### 5.4. Sequences Are Not Gapless Business Counters

Sequences typically do not roll back allocated values. A transaction that fetches `nextval` and then rolls back still consumes that number. Optimizers can also pre-allocate a block and then the application restarts, leaving gaps.

## 6. allocationSize and Sequence Increment

`allocationSize` describes how many identifiers the provider can allocate from a single sequence fetch under the generator/optimizer mechanism.

~~~java
@SequenceGenerator(
    name = "order_id_gen",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
~~~

### 6.1. Why Is Allocation Needed?

If every entity called the database sequence individually, a batch of 10,000 rows would generate many sequence round trips. Pooled optimizers fetch a block and hand out IDs within that block on the application side.

### 6.2. Pooled Allocation Concept

Suppose the block size is 50. Instead of querying the database per entity, Hibernate fetches one sequence value as an anchor per the optimizer and allocates a range of IDs within the block. The exact start/end interpretation depends on the optimizer (`pooled` vs `pooled-lo`) and initial value.

Do not assume the `nextval` value is always the first ID in the block. Inspect the SQL/optimizer of the running Hibernate version.

### 6.3. Sequence INCREMENT BY Must Match

With a pooled optimizer, the sequence increment generally needs to match the allocation size per the generator contract. If the annotation declares 50 while the database sequence increments by 1, Hibernate may report a mismatch, adjust per a mismatch strategy, or risk unsafe allocation if misconfigured.

### 6.4. Do Not Arbitrarily Change allocationSize While Running

If app version A uses block 50 and version B switches to 1, instances may share a sequence with conflicting assumptions. During rolling deployments where both versions coexist, generator compatibility is required; this change needs a migration and rollout plan.

### 6.5. Mismatch Strategy Setting

Hibernate has configuration for sequence increment size mismatches such as `hibernate.id.sequence.increment_size_mismatch_strategy` in supporting versions. Options and defaults vary by version; consult documentation/provider config for the target version. In production, prefer matching the schema sequence to the generator contract and using logs/exceptions to catch mismatches rather than relying on uncontrolled auto-fixes.

## 7. Pooled and pooled-lo Optimizers

Hibernate offers several optimizers for sequence generators. Two common names:

- `pooled`
- `pooled-lo`

Both reduce database sequence calls by allocating a batch of IDs per sequence fetch, but they differ in how they interpret the sequence value and allocation boundaries.

### 7.1. Why Is the Optimizer an Important Upgrade Detail?

Multiple application instances may run concurrently. When each instance allocates IDs from its block, blocks must not overlap. Sequence increment and optimizer must agree to guarantee uniqueness across:

- Multiple threads in one JVM.
- Multiple application instances.
- Multiple pods/servers.
- Old and new application versions during a rolling deployment.

### 7.2. Do Not Compute Blocks Using Naive Formulas

Hi-lo examples often differ in how high/low values are used. Do not write a migration script assuming `nextval * allocationSize` without verifying the actual optimizer.

### 7.3. Restarts Can Discard Unused Portions of a Block

If an instance acquires a block of 50, uses only 3 IDs, and restarts, the remaining IDs may never be assigned. Gaps are normal.

### 7.4. Sequence Values Do Not Necessarily Step by One

When a database sequence increments by the allocation block, observed `nextval` values jump by the block size. Do not use sequence state to count "how many rows were created".

### 7.5. Verify the Optimizer via SQL/Logs

In tests/diagnostics:

- Enable SQL logging to observe sequence calls.
- Check the Hibernate version and generator metadata.
- Check the database sequence increment.
- Create multiple entities across multiple transactions.
- Run multiple application instances if concurrency verification is needed.

Do not look solely at the `allocationSize` annotation and assume the runtime optimizer.

## 8. Initial Value, Start Value, and Sequence State

`@SequenceGenerator` has `initialValue` and `allocationSize`. A database sequence also has `START WITH` and `INCREMENT BY`.

~~~java
@SequenceGenerator(
    name = "order_id_gen",
    sequenceName = "purchase_order_seq",
    initialValue = 1,
    allocationSize = 50
)
~~~

### 8.1. Initial Value Is Not the Current Sequence Value

`initialValue` describes the starting value when the generator/schema is created from metadata. If the production sequence already exists, changing the annotation does not reset the existing sequence to `initialValue`.

### 8.2. Migrations Should Not Reset Sequences Blindly

If a table has IDs up to 50000 and the sequence is reset to 1, new `INSERT`s can collide with existing primary keys. Synchronize sequence state with actual data and the optimizer.

### 8.3. PostgreSQL setval

For a simple sequence with increment 1, for example:

~~~sql
SELECT setval(
    'purchase_order_seq',
    COALESCE((SELECT MAX(id) FROM purchase_orders), 1),
    EXISTS (SELECT 1 FROM purchase_orders)
);
~~~

If the table is empty, `is_called=false` causes the next `nextval` to return the sequence's start value; if rows exist, the sequence is marked called at `max(id)`, so the next call advances by the increment. This is a PostgreSQL example for a simple sequence, not a safe formula for every pooled optimizer/allocation size.

### 8.4. Pooled Sequences Must Be Synchronized According to the Optimizer

With `allocationSize` greater than 1, `setval` must account for how Hibernate interprets high/low values and increments. The sequence value may need to sit on an appropriate block boundary per the generator contract. Do not run a generic `MAX(id)` formula across every system before verifying the optimizer/version.

### 8.5. A Sequence Can Be Shared Across Multiple Tables

If one sequence allocates IDs for multiple entity tables, synchronization must consider `MAX` across all participating tables, not just one table. Better yet, clearly define sequence ownership and migrations.

## 9. Dedicated Sequence per Entity or Shared Sequence?

### 9.1. Dedicated Sequence

~~~java
@SequenceGenerator(
    name = "purchase_order_gen",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
~~~

~~~java
@SequenceGenerator(
    name = "customer_gen",
    sequenceName = "customer_seq",
    allocationSize = 50
)
~~~

Advantages:

- Clear names, easy to verify ownership.
- Generator can be tuned per entity.
- Easy to synchronize sequence state with its corresponding table.

The cost is more database objects and migrations.

### 9.2. Shared Sequence

Multiple entities can share a sequence if system-wide ID uniqueness is desired. In that case, an ID might belong to an `Order` or a `Customer`; the entity type still needs to be identified separately.

The advantage is fewer sequence objects. The disadvantage is that sequence state does not map directly to `MAX(id)` of a single table; migrations/diagnostics must know every consumer.

### 9.3. Do Not Share a Sequence Just to Avoid Declarations

A shared sequence can make ID ranges hard to read and migrations complex. Choose based on global identity requirements, schema ownership, and operations.

### 9.4. Do Not Use Logical Sequence Names as a Business API

Sequence names are persistence details. External consumers should not call a sequence directly to obtain an order number if the generator contract belongs to Hibernate.

## 10. TABLE Generator

JPA:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "order_table_gen"
)
@TableGenerator(
    name = "order_table_gen",
    table = "id_generator",
    pkColumnName = "generator_name",
    valueColumnName = "next_value",
    pkColumnValue = "purchase_order",
    allocationSize = 50
)
private Long id;
~~~

Illustrative generator table:

~~~sql
CREATE TABLE id_generator (
    generator_name VARCHAR(100) PRIMARY KEY,
    next_value BIGINT NOT NULL
);
~~~

### 10.1. How It Works

The provider reads/updates a row in the generator table to allocate IDs. Row locking or atomic updates protect number allocation across transactions.

### 10.2. Advantages

- Does not require database sequences/identity.
- Works across databases supporting table locking/update semantics.
- `allocationSize` can reduce generator-table hits.

### 10.3. Disadvantages

- Can create contention on the generator row/table.
- Requires proper indexing/PK and locking.
- Easily becomes a bottleneck under heavy writes.
- Migrations/initial row data must be exact.

### 10.4. Inspecting the Generator Row

~~~sql
SELECT generator_name, next_value
FROM id_generator
WHERE generator_name = 'purchase_order';
~~~

Tests should create multiple IDs and verify uniqueness/concurrency on the target database. Do not just assert a single entity has an ID.

## 11. UUID Identifiers

Jakarta Persistence 3.1 provides:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
~~~

Hibernate also supports:

~~~java
@Id
@UuidGenerator
private UUID id;
~~~

### 11.1. Advantages

- Generates IDs without a sequence round trip for a numeric key.
- Multiple application instances can generate IDs without a shared sequence.
- Useful for distributed writes, offline creation, or public identifiers.

### 11.2. Costs

- UUIDs are typically wider than `BIGINT`.
- Indexes/FKs can be larger.
- Random UUIDs can reduce locality / cause write amplification in some index structures.
- UUID storage format (native UUID, binary, char) affects size and driver mapping.

### 11.3. UUID Generator Style

Hibernate `@UuidGenerator` offers styles depending on version, such as `RANDOM` and `TIME`. Check the API version and database mapping; do not assume every Hibernate version produces the same UUID version/ordering.

### 11.4. Native UUID Type and Representation

PostgreSQL has a native `uuid` type. Other databases may store UUIDs as binary or character columns. Migrations and native SQL must use the right type/cast.

### 11.5. UUIDs Can Be Generated Before Persist

If IDs are generated in the application, an entity has an identifier upon instantiation. Spring Data `save()` decides `persist`/`merge` via its entity new-detection strategy; with assigned/pre-generated UUIDs, verify new-state/version detection.

### 11.6. UUIDs Do Not Replace Business Numbers

UIs/invoices may still require order numbers like `SO-2026-00042`. A UUID is a technical identifier; business numbers have their own issuance rules.

## 12. Assigned Identifiers and Composite Identifiers

Some systems import IDs from legacy sources:

~~~java
@Id
private Long id;
~~~

There is no `@GeneratedValue`; the application assigns the ID before `persist`.

### 12.1. When Appropriate

- IDs come from a source system with a stable contract.
- A composite key is a natural part of the domain.
- Data migration must preserve legacy IDs.
- IDs are generated by a separate distributed service.

### 12.2. Risks

- Duplicate IDs if the source does not guarantee uniqueness.
- Spring Data new detection may treat an entity with an ID as existing and call `merge`.
- No database generator protection if the app assigns duplicates.
- Must check sequence state if importing into a table that still uses a sequence for new rows.

### 12.3. Persistable.isNew

Spring Data JPA lets an entity implement `Persistable<ID>` to control new detection. Use this when IDs are assigned before `persist` and default detection does not fit; manage the new/persisted flag accurately across the lifecycle.

### 12.4. Composite IDs

JPA supports `@EmbeddedId` and `@IdClass`. Composite identifiers normally do not use a simple generated value like `IDENTITY` for the whole key; key components and association mappings must be designed explicitly.

### 12.5. @MapsId

`@MapsId` is used when an association contributes part or all of a derived identifier, such as a child sharing a parent key. When upgrading Hibernate, verify insert order, referenced columns, and column ownership with integration tests.

## 13. Sequences and JDBC Insert Batching

A batch creating many orders:

~~~java
for (int i = 0; i < 1000; i++) {
    entityManager.persist(new PurchaseOrder(...));
}
entityManager.flush();
~~~

### 13.1. With IDENTITY

Hibernate needs the generated key from the database after `INSERT`; this usually restricts `INSERT` batching under normal Hibernate/JDBC mechanisms.

### 13.2. With SEQUENCE

Hibernate can allocate IDs upfront, then group `INSERT` statements via:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
~~~

### 13.3. Batch Size Is Not allocationSize

| Setting | Purpose |
|---|---|
| `allocationSize` | Number of IDs allocated per generator/optimizer block |
| `hibernate.jdbc.batch_size` | Number of JDBC statements grouped into a batch |
| `hibernate.default_batch_fetch_size` | Batches lazy `SELECT` loads |

These three settings do not substitute for one another.

### 13.4. Sequence Preallocation and Insert Batching Together

An application may fetch a block of IDs and send `INSERT`s in JDBC batches. If the transaction rolls back, the block/sequence values may still be consumed. That is a trade-off between throughput and contiguous IDs.

### 13.5. Measure Real Performance

Compare `IDENTITY` and `SEQUENCE` using the same database, row count, batch size, and network/transaction settings. Do not extrapolate from H2 because engine/driver behavior differs.

## 14. AUTO and Dialect Changes When Upgrading

Entity:

~~~java
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
~~~

When the database or dialect changes:

- The provider may choose a different generator.
- New DDL may expect a different sequence/table.
- `INSERT` SQL may change.
- Optimizer/allocation size may differ.
- The old schema may lack the database object expected by the new mapping.

### 14.1. AUTO Increases Provider Coupling

JPA leaves the decision to the provider. This can be convenient, but it is not a schema contract independent of Hibernate.

### 14.2. When Schema Stability Is Needed, Declare Explicitly

~~~java
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "purchase_order_id_gen"
)
~~~

and `@SequenceGenerator` with an explicit sequence name, schema, and allocation size.

### 14.3. Explicit SEQUENCE Still Requires Migration

The annotation does not ensure the production sequence exists, has the right increment, or has a state higher than imported IDs. DDL/migrations and runtime tests are still required.

### 14.4. Inspect Generated SQL After Upgrading

In integration tests:

- Check which sequence Hibernate calls.
- Check the `INSERT` target table/columns.
- Verify generated IDs.
- Verify sequence state.
- Verify batch behavior if important.

Do not rely solely on annotation diffs.

## 15. Naming Strategies Have Two Layers

Hibernate has two key concepts:

1. **ImplicitNamingStrategy**: determines the logical name when the mapping does not declare an explicit name.
2. **PhysicalNamingStrategy**: transforms the logical name into the physical identifier used by the database.

Example:

~~~java
@Entity
class PurchaseOrder {
    private Instant createdAt;
}
~~~

Logical names may resemble:

~~~text
PurchaseOrder
createdAt
~~~

The physical naming strategy may turn them into:

~~~text
purchase_order
created_at
~~~

### 15.1. Implicit Naming

Without `@Table(name=...)`, Hibernate infers the table name. Without `@Column(name=...)`, Hibernate infers the column name from the property/attribute and context.

### 15.2. Physical Naming

A physical naming strategy can apply `snake_case`, lowercase, prefix/suffix, or project naming conventions to logical identifiers.

### 15.3. Explicit Names Can Still Pass Through the Physical Strategy

`@Table(name = "PurchaseOrder")` generally supplies an explicit logical name; the physical naming strategy may still transform that identifier depending on its implementation. Do not assume an explicit annotation always bypasses every physical naming transformation.

### 15.4. Naming Strategies Do Not Migrate Data

Changing `createdAt` to `created_at` in mappings does not automatically rename production columns. You need a migration to change the schema or configure a naming strategy compatible with the current schema.

## 16. ImplicitNamingStrategy and PhysicalNamingStrategy in Spring Boot

Hibernate defines naming strategy SPIs; Spring Boot may provide its own defaults/integrations.

Common Spring Boot properties:

~~~yaml
spring:
  jpa:
    hibernate:
      naming:
        implicit-strategy: org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
        physical-strategy: org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
~~~

Class and property names must be verified against your Spring Boot/Hibernate version. Some older Boot versions used Spring-specific classes like `SpringPhysicalNamingStrategy`; newer versions use `CamelCaseToUnderscoresNamingStrategy`. Do not copy old class names into a new version without checking dependencies.

### 16.1. Direct Hibernate Properties

Hibernate accepts:

~~~properties
hibernate.implicit_naming_strategy=...
hibernate.physical_naming_strategy=...
~~~

Spring Boot has its own configuration namespace that passes values into Hibernate. Avoid declaring the same strategy in multiple places with conflicting values.

### 16.2. Defaults Depend on Integration

Standalone Hibernate, Spring Boot, and custom persistence bootstraps can pick different defaults. When upgrading, inspect effective configuration/logs or actual metadata.

### 16.3. Custom Naming Strategies

A class implementing `PhysicalNamingStrategy` can override:

- Table names.
- Column names.
- Sequence names.
- Schema names.
- Catalog names.

If a custom strategy handles only tables/columns and omits sequences, generator names may deviate from project conventions.

### 16.4. Keep Strategies Stable Across Upgrades

If the production schema was created with a custom strategy, keep a compatible strategy or run a migration to rename objects before switching. Do not swap default classes expecting Hibernate to magically find old objects.

## 17. Generator Name, Logical Sequence, and Physical Sequence

There are at least three naming layers:

~~~java
@SequenceGenerator(
    name = "purchase_order_id_gen",
    sequenceName = "purchase_order_seq",
    schema = "app"
)
~~~

| Element | Example | Meaning |
|---|---|---|
| Generator name | `purchase_order_id_gen` | Logical name referenced in mappings |
| Logical sequence name | `purchase_order_seq` | Sequence name declared in the annotation |
| Physical qualified name | `app.purchase_order_seq` | Database object after naming/schema resolution |

### 17.1. Generator Name Is Not a Database Object

Do not run:

~~~sql
SELECT nextval('purchase_order_id_gen');
~~~

unless the database actually has a sequence with that name. Normally this name is only generator metadata.

### 17.2. Schema/Catalog

A sequence may reside in a dedicated schema. If mappings omit `schema` and connection `search_path` changes, Hibernate may look up the sequence in another schema or report a missing object.

### 17.3. Sequence Names Also Go Through Naming

`PhysicalNamingStrategy` has callbacks for sequence names in the Hibernate SPI. Inspect DDL/runtime SQL to know the final name; do not just read `sequenceName` in the annotation.

### 17.4. Naming Collisions

Two generators/entities can end up with the same sequence name after:

- Converting camelCase to `snake_case`.
- Truncating to database identifier length limits.
- Adding prefixes/suffixes.
- Lowercasing/uppercasing.

Test metadata and catalogs to detect collisions/truncation.

## 18. Implicit Sequence Naming and Changes Across Hibernate Versions

When using a sequence generator without declaring an explicit `sequenceName`, Hibernate must pick a database object name per the version/provider naming rules.

Hibernate 6 has `ImplicitDatabaseObjectNamingStrategy` and the related property:

~~~properties
hibernate.id.db_structure_naming_strategy=...
~~~

Exact options/behaviors depend on the Hibernate version; strategies such as `standard`, `legacy`, and `single` are commonly referenced.

### 18.1. Why Is This a Migration Concern?

An older version might use a shared sequence; a newer version might derive a per-entity sequence name or follow different rules. Production schemas already have the old sequence, whereas new mappings might call a non-existent new sequence.

### 18.2. Do Not Rely on Default Implicit Sequence Names

When long-term schema compatibility is required, declare:

~~~java
@SequenceGenerator(
    name = "order_gen",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
~~~

and create that object via migrations. This establishes a clearer contract than relying on default naming.

### 18.3. If Legacy Naming Must Be Preserved

You can use a naming strategy compatibility setting appropriate for your Hibernate version or an explicit `sequenceName`. Before picking `hibernate.id.db_structure_naming_strategy`, check the target version and documented behavior; do not guess values because the same strategy name can have changed defaults/semantics.

### 18.4. Avoid Accidentally Creating Parallel Sequences

If a migration creates `purchase_order_seq` while newer Hibernate calls `purchase_order_seq_seq`, two sequences may coexist. The application runs for a while leaving the old sequence unused; when rolling back the app version or deploying an old instance, ID allocations can collide if both generators are uncoordinated.

## 19. Naming Strategies for Tables and Columns

Example:

~~~java
@Entity
@Table(name = "PurchaseOrder")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "createdAt")
    private Instant createdAt;
}
~~~

The physical strategy may produce:

~~~text
purchase_order
created_at
~~~

### 19.1. Legacy Schemas Using PascalCase

If the database already has `"PurchaseOrder"` and `"createdAt"` created as quoted identifiers, switching to lowercase `snake_case` is not automatically compatible. PostgreSQL distinguishes quoted mixed-case identifiers.

### 19.2. Schema Migrations Must Rename Intentionally

~~~sql
ALTER TABLE "PurchaseOrder"
RENAME TO purchase_order;

ALTER TABLE purchase_order
RENAME COLUMN "createdAt" TO created_at;
~~~

This is a PostgreSQL example; inspect dependencies such as views, triggers, functions, grants, indexes, and external SQL before renaming.

### 19.3. Do Not Let Entity Mappings and Migrations Follow Different Rules

If a migration creates `purchase_order` while the physical strategy maps to `purchase_orders`, the application may fail with table not found. Use explicit `@Table`/`@Column` plus a consistent strategy, or test the schema catalog after migrations.

### 19.4. Long Names and Truncation

Databases impose identifier length limits. Two distinct logical names can be truncated to the same physical name. Custom naming strategies should generate deterministic names avoiding collisions; database catalog tests help detect them.

## 20. Quoted Identifiers, Case Folding, and Reserved Words

Names like `order`, `user`, `group`, and `key` can collide with reserved words or complicate native SQL.

### 20.1. Avoid Reserved Words When Possible

Prefer names such as:

~~~text
purchase_order
app_user
order_group
~~~

rather than naming tables `order` or `user` and having to quote them in every SQL query.

### 20.2. PostgreSQL Unquoted Identifiers

PostgreSQL folds unquoted identifiers to lowercase. Unquoted `PurchaseOrder` is resolved as `purchaseorder`, whereas `"PurchaseOrder"` preserves case.

### 20.3. Quoting in Hibernate

Hibernate supports quoted identifiers in provider/dialect-dependent ways, such as backticks in certain mapping annotations or standard JPA quoted names. Check the syntax of your version; do not mix quoting styles across Java annotations, SQL migrations, and the database.

### 20.4. Global Quoting

Some settings quote all identifiers, such as `hibernate.globally_quoted_identifiers`. Enabling global quoting on an existing schema can change how the database resolves case-sensitive names. Do not enable it merely to work around a reserved word; verify migrations/schema first.

### 20.5. Test Native SQL

Native SQL must use exact physical quoted/unquoted names. JPQL uses entity/property names; native SQL uses database table/column names. Those two namespaces are not identical.

## 21. Naming Strategies and Association Columns

Implicit naming especially causes surprises with:

- `@JoinColumn`.
- `@JoinTable`.
- `@Embedded` attributes.
- `@ElementCollection`.
- Inheritance discriminator columns.
- Secondary tables.

Example:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

The provider can derive the join column from property/entity identifiers. If the strategy changes, the physical FK column name may change.

### 21.1. Declare Important Relationship Names Explicitly

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

Explicit names clarify the contract, though you must still check physical naming transformations and the database schema.

### 21.2. Join Tables

~~~java
@ManyToMany
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id")
)
private Set<Role> roles;
~~~

Changing implicit naming can affect join table/column names if undeclared. Migrations must track all database objects, not only entity tables.

### 21.3. Composite FKs

With `@JoinColumns`, every physical column name and `referencedColumnName` must match DDL. Naming strategies can make final names differ from annotation logical names; verify generated SQL and schema.

## 22. Schema, Catalog, and search_path

A sequence/table can be qualified:

~~~java
@Table(name = "purchase_orders", schema = "app")
~~~

~~~java
@SequenceGenerator(
    name = "order_gen",
    sequenceName = "purchase_order_seq",
    schema = "app"
)
~~~

### 22.1. Default Schema

Hibernate can use default schema/catalog configuration or JDBC connection defaults. PostgreSQL also has `search_path`.

### 22.2. Search Path Can Make Tests Pass While Production Fails

A test database user may default to schema `public`, whereas the production app user has `search_path=app,public`. Unqualified sequences may resolve differently.

### 22.3. Inspect current_schema/search_path

~~~sql
SELECT current_schema(), current_schemas(true);
SHOW search_path;
~~~

This is a PostgreSQL diagnostic. Test using the runtime database role to see actual schema resolution.

### 22.4. Grants

A sequence may exist while the app user lacks appropriate `USAGE`/`SELECT`/`UPDATE` privileges. Test using the runtime role; running migrations as owner and testing as superuser can mask permission errors.

## 23. Changing a Naming Strategy Is a Schema Migration

Suppose the old version has:

~~~text
purchaseOrder
createdAt
hibernate_sequence
~~~

And the new version intends:

~~~text
purchase_order
created_at
purchase_order_seq
~~~

This is a database contract change, not just a Java refactor.

### 23.1. Build an Old → New Mapping

| Old object | New object | Consumers to check |
|---|---|---|
| Table `purchaseOrder` | `purchase_order` | Hibernate, views, reports, ETL |
| Column `createdAt` | `created_at` | Native SQL, BI, triggers |
| Sequence `hibernate_sequence` | `purchase_order_seq` | Hibernate instances, jobs, scripts |
| Old join table | `user_roles` | Association mappings, migrations |

### 23.2. Expand–Migrate–Contract

For systems needing zero/low downtime:

1. Add new objects or a compatibility layer.
2. Synchronize data/sequence state.
3. Deploy an app version able to operate with the transitional schema.
4. Switch reads/writes to new objects.
5. Confirm no old consumers remain.
6. Drop old objects in a later release.

You cannot always keep two independent sequences for the same table and have both safely allocate IDs; you need a clear coordination plan.

### 23.3. Views/Aliases Do Not Replace All Object Renames

A compatibility view can help some old `SELECT`s, yet does not necessarily support `INSERT`/`UPDATE`/sequence calls like the old table. For sequences, compatibility wrappers require dedicated design.

### 23.4. Do Not Rename a Sequence While Old Apps Still Call It

Rolling deployments can have old and new pods running concurrently. If an old pod calls `hibernate_sequence` and a new pod calls `purchase_order_seq`, two sequences can allocate uncoordinated ranges. Before cutover, ensure a shared ID source or a rollout guaranteeing no concurrent writers use two independent sources.

## 24. Migrating Sequence State After Import/Backfill

A data import workflow:

1. Import rows preserving IDs from legacy.
2. The table already contains IDs up to 100000.
3. The Hibernate sequence is still around 1–5000.
4. New `INSERT`s can collide on the primary key.

### 24.1. Check Max ID

~~~sql
SELECT MAX(id) FROM purchase_orders;
~~~

### 24.2. Check Sequence State on PostgreSQL

~~~sql
SELECT last_value, is_called
FROM purchase_order_seq;
~~~

Reading sequence metadata may require appropriate privileges.

### 24.3. Simple Sequence Synchronization

For a simple generator with increment 1:

~~~sql
SELECT setval(
    'purchase_order_seq',
    COALESCE((SELECT MAX(id) FROM purchase_orders), 1),
    EXISTS (SELECT 1 FROM purchase_orders)
);
~~~

### 24.4. Verify the Optimizer Before Using the Formula

If `allocationSize > 1` and Hibernate uses `pooled`/`pooled-lo`, sequence increment and next value must align with the optimizer. The simple formula above may be insufficient or unsafe. Verify against your Hibernate version, generator configuration, and actual SQL sequence calls.

### 24.5. Multiple Tables Sharing a Sequence

If a sequence serves multiple tables, `MAX(id)` must be determined across the entire consumer namespace. Do not synchronize against one table and let another collide.

### 24.6. Do Not Arbitrarily Reset Sequences While Apps Are Writing

An app instance may still hold a pre-allocated block of IDs. Resetting the sequence while instances use old blocks can cause overlaps. Perform maintenance under a rollout/quiesce strategy, or use a transition mechanism tested with concurrent writers.

## 25. Migration Changing allocationSize

Suppose old:

~~~java
allocationSize = 1
~~~

new:

~~~java
allocationSize = 50
~~~

### 25.1. Check All Three Components

- Annotation/generator metadata.
- Database sequence `INCREMENT BY`.
- Hibernate runtime optimizer.

### 25.2. Sequence Increment

Illustrative PostgreSQL migration:

~~~sql
ALTER SEQUENCE purchase_order_seq INCREMENT BY 50;
~~~

Run this only if the target optimizer/generator contract expects increment 50. If the provider uses a different optimizer, this DDL can be wrong.

### 25.3. Old and New Version Rollout

Do not assume two versions can share a sequence after the increment changes. Check the compatibility matrix or use a downtime/stop-the-world window for incompatible changes.

### 25.4. App Version Rollback

If the new app has used block 50 and sequence increment 50, rolling back to an old app with allocation 1 can cause mismatches or allocate IDs violating assumptions. The rollback plan must cover schema/generator compatibility, not only binary redeployment.

## 26. Custom Naming Strategies and Compatibility Tests

A custom strategy might look like:

~~~java
public class LegacyPhysicalNamingStrategy
        extends PhysicalNamingStrategyStandardImpl {

    @Override
    public Identifier toPhysicalTableName(
            Identifier name,
            JdbcEnvironment context) {
        // Transform logical table name per legacy rules.
        return name;
    }
}
~~~

This is an illustrative skeleton; a real implementation must handle quoting and catalog/schema/table/sequence/column names consistently.

### 26.1. Do Not Override Partially and Forget Sequences

If a strategy transforms tables/columns but not sequences, generator names may follow a different default. For naming compatibility, test all object categories.

### 26.2. Naming Strategies Must Be Deterministic

Do not use:

- Random suffixes.
- Current timestamps.
- Unpredictable environment-specific logic.
- Unstable locale-dependent lowercasing.

One logical identifier must yield the same physical identifier across every instance/version sharing the config.

### 26.3. Avoid Name Collisions After Normalization

For example, `orderItem` and `order_item` may both map to `order_item`. Custom strategies can check for naming collisions during bootstrap/schema tests.

### 26.4. Test Using Metadata and SQL

Boot the `SessionFactory`, run persist/query operations, capture SQL, and inspect schema catalogs. Unit testing `toPhysicalColumnName` alone is not enough; final behavior depends on Hibernate bootstrap and the dialect.

## 27. Inspecting Generator Metadata and Actual SQL

An upgrade process:

1. Record old Hibernate/Spring Boot/JPA versions.
2. Record new versions.
3. Identify which entities use `AUTO`/`IDENTITY`/`SEQUENCE`/`TABLE`/`UUID`/assigned.
4. Record generator name, `sequenceName`, `schema`, `initialValue`, `allocationSize`.
5. Identify physical naming strategy and implicit sequence naming strategy.
6. Run integration tests on the production database version.
7. Capture SQL before/after.
8. Inspect schema objects and sequence state.

### 27.1. SQL Logging

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Bind `TRACE` can log identifiers and sensitive data; enable only in controlled test/diagnostic environments, not broadly in production.

### 27.2. Observing Sequence Calls

With PostgreSQL, you may see SQL like:

~~~sql
select nextval('app.purchase_order_seq');
~~~

The final name may be quoted/qualified differently. This is illustrative SQL; capture your application's runtime SQL to verify exactly.

### 27.3. Verify DDL Beyond Hibernate Logs

Production schemas are managed by Flyway/Liquibase. Read migrations and database catalogs; Hibernate-generated DDL in tests is not the source of truth if production does not use `ddl-auto`.

### 27.4. Do Not Assert Full Alias/Query Strings

Hibernate versions may change aliases/formatting. Assert sequence names, table names, column names, and required semantics; avoid coupling to generated aliases.

## 28. PostgreSQL Catalog Queries to Verify Names

### 28.1. Tables/Columns

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'purchase_orders'
ORDER BY ordinal_position;
~~~

### 28.2. Sequences

~~~sql
SELECT
    schemaname,
    sequencename,
    start_value,
    min_value,
    max_value,
    increment_by,
    cycle,
    cache_size
FROM pg_sequences
WHERE schemaname = 'app';
~~~

### 28.3. Sequence State

~~~sql
SELECT last_value, is_called
FROM app.purchase_order_seq;
~~~

### 28.4. Dependencies

You can inspect sequence dependencies with identity/serial columns via PostgreSQL catalogs. Identity columns often have different dependencies from manually invoked sequences; when migrating/renaming, inspect dependencies rather than searching only for string names.

### 28.5. Inspect Schema and Quoting

~~~sql
SELECT current_schema();
SHOW search_path;
~~~

These queries are PostgreSQL-specific. Use the runtime role to confirm object resolution/permissions.

## 29. What Can Hibernate Schema Validation Miss?

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

`validate` is useful for catching certain mismatches between entity mappings and schema such as tables/columns/types. However, do not treat it as a complete audit of every database object.

You may still need separate checks for:

- Sequence increment/allocation compatibility per provider/version.
- Partial/expression indexes.
- Trigger/function bodies.
- RLS policies.
- Grants/permissions.
- Deferrable constraints.
- Stored procedures.
- Extensions.
- Generated column expressions.
- Naming collisions.

### 29.1. Migrations Are the Source of Truth

If Flyway/Liquibase manages the schema, test the real migration path and use Hibernate `validate` as a supplement. Do not use Hibernate `update` to adjust the production schema automatically.

### 29.2. Catalog Assertions

Write SQL tests checking sequence increments/names, indexes, and constraints that Hibernate `validate` does not fully cover.

### 29.3. Runtime Assertions

Persist multiple rows, read generated IDs, verify uniqueness, and query by physical object names. Catalogs may be right while the app user lacks permissions and still fails at runtime.

## 30. Spring Boot Properties When Upgrading

Illustrative configuration:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
      naming:
        implicit-strategy: org.hibernate.boot.model.naming.ImplicitNamingStrategyJpaCompliantImpl
        physical-strategy: org.hibernate.boot.model.naming.CamelCaseToUnderscoresNamingStrategy
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
        id:
          db_structure_naming_strategy: standard
~~~

Do not copy this entire YAML as a default configuration for every project. Class names, property bindings, and accepted strategy values depend on Hibernate/Spring Boot versions.

### 30.1. Avoid Duplicate Config Declarations

A property can be set in:

- `application.yml`.
- Application profiles.
- Environment variables.
- JVM system properties.
- Spring test properties.
- Custom `EntityManagerFactory` beans.

The final effective value may not be what is in the YAML file you are reading. Check the effective configuration.

### 30.2. Test Profiles Should Not Silently Change Naming Strategies

If H2 tests use a different naming strategy from production PostgreSQL, passing H2 schemas do not prove production schemas. Use the same naming configuration or test against the real DB.

### 30.3. Do Not Hardcode Legacy Dialects

Modern Hibernate can auto-detect the dialect from JDBC metadata. An explicit legacy dialect or deprecated/removed class can cause upgrade errors. Override only with a clear reason, using a version-compatible class.

## 31. Upgrading Hibernate 5 to 6 or 6 to 7: What to Check?

A major upgrade can change:

- Bootstrapping and APIs.
- Dialect classes.
- Type system and JDBC mappings.
- SQL rendering.
- Generator defaults/naming.
- Implicit database object naming.
- Sequence optimizer behavior/configuration.
- Schema generation/validation.
- Identifier quoting and metadata interpretation.

### 31.1. Do Not Only Compile

Compiling code does not prove migration/schema/generator compatibility. Errors often surface only when `SessionFactory` boots or on the first `INSERT` calling a sequence.

### 31.2. Check Deprecations Before Upgrading

Replace deprecated generator APIs, old dialect classes, custom naming strategies using old SPIs, and unsupported properties. Follow the migration guide for the exact version.

### 31.3. Baseline Schema Before and After

Dump database object names/definitions:

- Tables/columns.
- PK/FK/unique/check constraints.
- Indexes.
- Sequences.
- Triggers/functions.

Compare against planned new migrations. Do not use H2 DDL output as a PostgreSQL baseline.

### 31.4. Run Old and New Apps on the Compatibility Schema Branch

If rolling upgrades are needed, test both old and new binaries against the transitional schema. An older app version might not understand new naming/generators even when the new app runs fine.

## 32. Migration Changing IDENTITY to SEQUENCE

This is a major change because generators and DDL differ.

### 32.1. Inventory Data

~~~sql
SELECT MAX(id) FROM purchase_orders;
~~~

Check primary keys, foreign keys, and any external consumers storing IDs.

### 32.2. Create the New Sequence

~~~sql
CREATE SEQUENCE app.purchase_order_seq
    START WITH 1
    INCREMENT BY 1;
~~~

This is only a simple generator with `allocationSize=1`. If using pooled allocation, design the increment/optimizer accordingly.

### 32.3. Synchronize Sequence with Data

With increment 1, you can use a suitable `setval` formula. If the table is empty, ensure `nextval` starts properly; if rows exist, ensure new IDs exceed `MAX(id)`.

### 32.4. Deploy New Mapping

Switch `GenerationType.IDENTITY` to `SEQUENCE` with the migrated explicit `sequenceName` and `allocationSize`. Test the new app against a database containing existing data.

### 32.5. Rolling Deployment

If the old app still uses the identity column while the new app uses the sequence, the two generators can diverge. You need a maintenance/downtime cutover or a compatibility design so both writers obtain IDs from a unified source.

### 32.6. Rollback

Rolling back the app version does not roll back sequence state/DDL. Keep the schema compatible or have a tested rollback migration; do not immediately drop the new sequence once the new app has issued IDs.

## 33. Migration Changing Sequence Naming

Suppose old `hibernate_sequence`, new `purchase_order_seq`.

### 33.1. Do Not Create a New Sequence and Leave State at Default

If the new sequence starts at 1 while the table already has IDs, collisions will occur.

### 33.2. Transition Sequence State in a Controlled Way

For a simple generator, synchronize from `MAX(id)`. For a pooled optimizer, synchronize per increment/block semantics. If the sequence is shared by multiple entities, include all consumers.

### 33.3. Rename or Create-and-Copy?

PostgreSQL can rename sequences, though you must check:

- Do old mappings still call the old name?
- Do defaults/identity dependencies follow the rename?
- Are permissions/grants preserved?
- Do monitoring/scripts reference the old name?

Creating a new sequence can be safer for staged migrations, yet requires coordination to prevent two independent ID sources.

### 33.4. Test Old/New App Versions

Test:

1. Old app persists an entity.
2. Run migration.
3. New app persists another entity.
4. Verify no duplicate IDs.
5. If rolling, test both versions concurrently in a controlled environment.

## 34. Migration Changing Physical Naming Strategy

For example, from mixed case to `snake_case`:

~~~sql
ALTER TABLE app."PurchaseOrder"
RENAME TO purchase_order;

ALTER TABLE app.purchase_order
RENAME COLUMN "createdAt" TO created_at;
~~~

### 34.1. List All Objects

Include:

- Tables.
- Columns.
- Sequences.
- Join tables.
- Indexes.
- Constraints.
- Views/materialized views.
- Functions/triggers.
- Native SQL in the app.
- ETL/reporting jobs.

### 34.2. Explicit Names Reduce Reliance on Defaults

You can add explicit `@Table`, `@Column`, `@JoinColumn`, `@SequenceGenerator`. Still, the physical strategy may transform names; verify final output.

### 34.3. Do Not Rename Only One Side

If a migration renames a column while an old app version still queries the old name, deployment will fail. You need a compatibility plan for legacy readers/writers.

### 34.4. Rollback Naming

Rolling back a rename migration must consider new data and object dependencies. If a new app version has written data, test schema/app rollback beforehand.

## 35. Test Strategy: Verifying Generators Against a Real Database

A minimal integration test:

~~~java
@Test
void generatesDistinctOrderIds() {
    PurchaseOrder first = new PurchaseOrder(...);
    PurchaseOrder second = new PurchaseOrder(...);

    entityManager.persist(first);
    entityManager.persist(second);
    entityManager.flush();

    assertNotNull(first.getId());
    assertNotNull(second.getId());
    assertNotEquals(first.getId(), second.getId());
}
~~~

### 35.1. Do Not Assert Contiguousness

Avoid:

~~~java
assertEquals(first.getId() + 1, second.getId());
~~~

Sequences, pooling, rollbacks, and concurrent writers naturally create gaps.

### 35.2. Test Across Multiple Transactions

Create entities across separate transactions to confirm the generator continues working after commit/context restart.

### 35.3. Test Multiple Threads/Instances

If production runs multiple pods, concurrency tests need multiple sessions/connections and, if necessary, multiple application contexts/processes to verify sequence allocation blocks do not overlap.

### 35.4. Test Sequence Increment

Query catalogs to verify sequence increment matches `allocationSize`/optimizer. Do not assert only unique IDs in a single JVM; mismatches can surface across instances.

## 36. Testing Naming Strategies via Schema Metadata

A mapping test can persist an entity and then query the physical table:

~~~java
entityManager.persist(new PurchaseOrder(...));
entityManager.flush();

Integer count = jdbcTemplate.queryForObject(
    "select count(*) from app.purchase_order",
    Integer.class
);
~~~

### 36.1. Query Catalogs

PostgreSQL:

~~~sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'app';
~~~

### 36.2. Check Sequence Name

~~~sql
SELECT schemaname, sequencename, increment_by
FROM pg_sequences
WHERE schemaname = 'app';
~~~

### 36.3. Check Quoted Names

Catalog queries reveal actual physical names; a `"PurchaseOrder"` table and a `purchase_order` table are two distinct identifiers in PostgreSQL.

### 36.4. Test Custom Naming Strategies at Bootstrap

Boot `SessionFactory` with the actual custom strategy, run persist/query operations, and verify SQL/metadata. A standalone unit test of the strategy class does not prove Hibernate applies it to sequences/schemas.

## 37. Testcontainers and Migration Compatibility

When production uses PostgreSQL, run Testcontainers PostgreSQL matching the major version:

~~~java
@Testcontainers
@SpringBootTest
class IdentifierUpgradeIntegrationTest {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    EntityManager entityManager;

    @Autowired
    JdbcTemplate jdbcTemplate;
}
~~~

Dependencies/versions must match your project's Spring Boot/Testcontainers setup.

### 37.1. Test Migration from a Clean Database

1. Start container.
2. Run Flyway/Liquibase migrations.
3. Hibernate `ddl-auto=validate`.
4. Persist entities with the new generator.
5. Query physical names/sequence metadata.

### 37.2. Test Upgrade from an Old Schema

1. Create a database from the old migration version.
2. Seed representative IDs and real data.
3. Set sequence state like old production.
4. Run the new migration.
5. Boot the new app version.
6. Persist more rows.
7. Verify zero collisions and valid mappings.

### 37.3. Test Rolling Compatibility

If needed, run old and new apps against the same database in a dedicated test. Do not let two incompatible generators write concurrently in production merely because each version passes alone.

### 37.4. Pin Database Image

Use the PostgreSQL image version matching production; do not use `latest`. Testcontainers tests the real engine/version; H2 compatibility mode is no substitute.

## 38. Spring Data JPA and Assigned/Generated Identifiers

Spring Data `save()` may choose `persist` or `merge` based on entity new detection.

### 38.1. Null Generated ID

An entity with a generated `Long` ID is typically detected as new when the ID is `null`, then persisted.

### 38.2. Pre-Assigned UUIDs

If a UUID is generated in the constructor, the ID is already non-null before `save`. Spring Data may treat the entity as existing depending on version/new-detection rules and `@Version` properties. Test `save`/`merge` semantics or implement `Persistable` when appropriate.

### 38.3. Persistable

~~~java
@Entity
public class ImportedRecord implements Persistable<UUID> {
    @Id
    private UUID id;

    @Transient
    private boolean newEntity = true;

    @Override
    public UUID getId() { return id; }

    @Override
    public boolean isNew() { return newEntity; }

    @PostPersist
    @PostLoad
    void markNotNew() { newEntity = false; }
}
~~~

This is an illustrative template; lifecycle and serialization must be designed carefully. Do not add `Persistable` if default new detection already works properly.

### 38.4. Merge Is Not Insert

If Spring Data treats an entity as existing, `save()` may invoke `merge`. A new entity with a pre-assigned ID may trigger `SELECT`/`UPDATE`/`INSERT` behavior different from what you expect. Test SQL and row counts directly.

## 39. Checking Identifiers When Importing/Migrating Legacy Data

An import job may insert IDs manually:

~~~sql
INSERT INTO purchase_orders(id, order_number, ...)
VALUES (90001, 'SO-LEGACY', ...);
~~~

### 39.1. Synchronize the Generator After Import

If the table uses a sequence, synchronize sequence state per the optimizer. If using identity, explicit identity inserts and identity resets/overrides depend on the database.

### 39.2. Do Not Reset Sequences While Writers Are Active

Pause writers or use a cutover/locking plan. An application instance may hold an unused allocation block.

### 39.3. Multi-Batch Imports

If an import job and the online application write concurrently, ensure ID ranges cannot overlap. You can use a shared sequence, staging + remapping, or a reserved ID range per contract.

### 39.4. External References

If IDs were published to an event bus or external systems, changing generators must not reuse old IDs. Keep stable mappings/public identifiers or emit migration events per contract.

## 40. Sequences Do Not Guarantee Contiguous Business Numbers

Requirement:

~~~text
Invoice number: 000001, 000002, 000003, no gaps allowed
~~~

Regular sequences do not guarantee this because:

- Transaction rollbacks consume values.
- Concurrent transactions may commit in a different order than allocation.
- Pooled blocks can skip unused values after restarts.
- Sequence caches can lose unused values on database restart/crash.

### 40.1. Separate Primary Key and Invoice Number

Use a sequence/UUID for the PK. Business invoice numbers need a dedicated counter table/locking and workflow complying with legal requirements.

### 40.2. Per-Organization Row Counter

A design might use:

~~~sql
CREATE TABLE organization_counters (
    organization_id BIGINT NOT NULL,
    counter_name VARCHAR(50) NOT NULL,
    next_value BIGINT NOT NULL,
    PRIMARY KEY (organization_id, counter_name)
);
~~~

Allocate numbers via atomic `UPDATE`/`RETURNING` or row locks inside the transaction according to defined rollback/commit rules. PostgreSQL sequences never roll back; counter rows can roll back with the transaction but introduce contention.

### 40.3. Gapless Is Not Just SQL

Legal rules may require handling canceled invoices, voided numbers, audit trails, and multiple document types. Do not just write `MAX(invoice_no)+1`; design business rules, locking, and auditing properly.

## 41. Common Naming Errors When Upgrading

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| Table not found | Physical naming strategy changed | Compare mappings with schema catalog |
| Column not found | Implicit/physical column name changed | Explicit mapping or rename migration |
| Sequence does not exist | Implicit sequence naming changed | Explicit `sequenceName`/migration |
| Sequence increment mismatch | `allocationSize` differs from DDL | Align optimizer/increment |
| Duplicate ID after import | Sequence state below `MAX(id)` | Controlled sequence synchronization |
| Larger ID gaps after upgrade | Pooled allocation/restart | Accept gaps; do not use as business counter |
| Old and new apps allocate overlapping IDs | Two independent generators/sequences | Rollout compatibility and single shared source |
| Generator name not found | Confusing `name` with `sequenceName` | Distinguish logical generator from DB object |
| Sequence in wrong schema | Different `schema`/`search_path` | Qualify schema and check runtime role |
| Native SQL cannot find table | JPQL logical name used in SQL | Use physical table/column names |
| Quoted table not found | Different case folding/quoting | Avoid mixed case or quote consistently |
| Two truncated names collide | DB identifier length limit | Deterministic naming strategy + catalog tests |
| `@DataJpaTest` passes, production fails | H2 schema/naming differs | Testcontainers with production DB |
| `ddl-auto=create-drop` passes, migration fails | Hibernate creates its own schema | Test real Flyway/Liquibase migrations |
| UUID entity merged instead of persisted | Spring Data new detection | Test `isNew`/Version/`Persistable` |
| `IDENTITY` batching ineffective | Inserts require generated keys | Benchmark `SEQUENCE`/pooled if DB supports |
| `TABLE` generator contention | Single row allocating shared IDs | Sequence/UUID or optimize allocation |
| Sequence reset causes collisions | App holds pre-allocated ID block | Quiesce writers and migrate per optimizer |
| App rollback fails to run | Schema/generator changed one-way | Compatibility/rollback plan |

## 42. Pre- and Post-Upgrade Verification Process

### 42.1. Before Upgrading

Collect:

- Spring Boot, Hibernate ORM, Jakarta Persistence, and JDBC driver versions.
- Database vendor/version.
- All `@GeneratedValue` and generator definitions.
- Sequence/table names, schema, increment, cache.
- `allocationSize` and optimizer config.
- Implicit/physical naming strategy classes.
- Applied DDL migrations.
- Native SQL/ETL/scripts calling sequences directly.

### 42.2. In the Upgrade Branch

1. Run tests against the production database using containers.
2. Run migrations from the old schema.
3. Boot Hibernate `validate`.
4. Persist representative entities for each generator.
5. Capture sequence/`INSERT` SQL.
6. Inspect database catalogs.
7. Test concurrency/rolling compatibility if needed.

### 42.3. Before/After Comparison

| Item | Old version | New version | Decision |
|---|---|---|---|
| Generator strategy | `AUTO`/`SEQUENCE`/... | ... | Keep/change with migration |
| Sequence name | ... | ... | Compatible/rename |
| Allocation size | ... | ... | Match increment |
| Optimizer | ... | ... | Non-overlapping blocks |
| Physical naming | ... | ... | Match schema |
| Implicit naming | ... | ... | Explicit/legacy compatibility |
| Generated SQL | ... | ... | Verified |
| DDL/catalog | ... | ... | Migration accurate |

### 42.4. After Upgrading

Monitor:

- Duplicate key/sequence mismatch exceptions.
- SQL table/column/sequence not found errors.
- Sequence usage rate.
- ID generation latency.
- Insert batching effectiveness.
- Migration logs.
- DB connection role/schema/`search_path`.

## 43. Example Explicit Mapping for Production PostgreSQL

Entity:

~~~java
@Entity
@Table(name = "purchase_orders", schema = "app")
public class PurchaseOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_id_gen"
    )
    @SequenceGenerator(
        name = "purchase_order_id_gen",
        sequenceName = "purchase_order_seq",
        schema = "app",
        initialValue = 1,
        allocationSize = 50
    )
    private Long id;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;
}
~~~

Illustrative migration for pooled allocation 50:

~~~sql
CREATE SCHEMA IF NOT EXISTS app;

CREATE SEQUENCE app.purchase_order_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE app.purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
~~~

**Important:** this example must be checked against your optimizer/Hibernate version. If Hibernate is configured with sequence increment 1 or a non-pooled optimizer, DDL increment 50 is inappropriate. Verify `nextval` SQL and mismatch behavior on your target version before applying.

### 43.1. Post-Migration Check

~~~sql
SELECT schemaname, sequencename, increment_by
FROM pg_sequences
WHERE schemaname = 'app'
  AND sequencename = 'purchase_order_seq';
~~~

### 43.2. Persist and Verify

~~~java
entityManager.persist(new PurchaseOrder(...));
entityManager.flush();
assertNotNull(order.getId());
~~~

Then query the row via JDBC by ID and query the sequence catalog. Do not assert contiguous IDs.

## 44. Checklist for Auditing Naming and Identifier Strategies

1. Does each entity use `IDENTITY`, `SEQUENCE`, `TABLE`, `UUID`, `AUTO`, or assigned?
2. Does that strategy fit the production database and write workload?
3. Could `AUTO` pick a different generator when dialect/version changes?
4. Is the logical generator name confused with the database sequence name?
5. Are sequence name/schema/catalog declared explicitly?
6. Does `allocationSize` match the optimizer and database sequence increment?
7. Are multiple app instances or rolling versions allocating IDs concurrently?
8. Is the optimizer `pooled`/`pooled-lo` or another strategy?
9. Are any sequences shared across multiple entities?
10. Is sequence state greater than the range of imported IDs?
11. Does any application instance hold an ID block during sequence migration/reset?
12. Does business code assume contiguous/gapless IDs?
13. Is the primary key ID used as an invoice/order business number?
14. Does `IDENTITY` affect JDBC insert batching?
15. Does `TABLE` generator cause contention?
16. Are UUID storage type/index sizes suitable for the database?
17. Does Spring Data new detection work properly for assigned UUID/Long IDs?
18. Which class is the current `ImplicitNamingStrategy`?
19. Which class is the current `PhysicalNamingStrategy`?
20. Does the naming strategy affect sequence/schema/catalog names?
21. Do explicit `@Table`/`@Column`/`@JoinColumn` match the physical schema?
22. Are there quoted identifiers, reserved words, mixed case, or identifier truncation?
23. Are `search_path`/default schema and app role permissions correct?
24. Does the new Hibernate version change implicit sequence naming defaults?
25. Is `hibernate.id.db_structure_naming_strategy` configured for compatibility?
26. Does any custom naming strategy use old/deprecated SPIs?
27. Did Flyway/Liquibase create/rename the right database objects?
28. Is Hibernate `ddl-auto=validate` used in its proper role?
29. Does Testcontainers use the exact production database vendor/version?
30. Are upgrades tested from old schemas with realistic data and sequence state?
31. Are multi-transaction/multi-instance tests verifying uniqueness?
32. Are SQL, database catalogs, and generated IDs verified after flush/commit?
33. Has the real app user been verified to have privileges to call the sequence?
34. Do binary/schema rollbacks preserve generator/naming compatibility?

## 45. Summary: Generators and Naming Are Part of the Schema Contract

~~~mermaid
flowchart TD
    A[Entity identifier mapping] --> B{Generation strategy}
    B --> C[IDENTITY]
    B --> D[SEQUENCE]
    B --> E[TABLE]
    B --> F[UUID / Assigned]
    D --> G[Optimizer + allocationSize]
    G --> H[Database sequence increment/state]
    A --> I[Logical table/column/sequence names]
    I --> J[Implicit naming]
    J --> K[Physical naming]
    K --> L[Schema/catalog/quoted identifiers]
    H --> M[Migration + runtime verification]
    L --> M
    M --> N[Upgrade-safe persistence]
~~~

Principles to remember:

1. **`IDENTITY`** gets IDs from the database on `INSERT`; simple, yet typically limits JDBC insert batching.
2. **`SEQUENCE`** allocates IDs independently of `INSERT` and can use pooled optimizers to reduce round trips; sequence increment must match allocation/optimizer.
3. **`TABLE`** generators use a table to issue IDs, which can cause contention under heavy write workloads.
4. **UUID/assigned IDs** fit distributed/import scenarios but carry their own storage, index, and Spring Data new-detection implications.
5. **`AUTO` depends on provider, dialect, and version.** When a schema needs fixed names/strategies, declare explicit generators.
6. **`allocationSize` differs from JDBC batch size.** One controls ID blocks; the other groups SQL writes.
7. **Sequences are not gapless.** Rollbacks, pooled blocks, and restarts create gaps; business numbers need their own mechanism.
8. **Generator name differs from `sequenceName`.** Logical JPA names are not database objects.
9. **Implicit naming determines missing logical names; physical naming maps them to database names.** Tables, columns, sequences, schemas, and join objects must all be checked.
10. **Changing a naming strategy is a schema migration.** New annotations do not automatically rename production tables/columns/sequences.
11. **Hibernate versions can change implicit sequence naming and generator behavior.** Check migration guides/version-specific config, especially on major upgrades.
12. **Synchronizing sequences after imports requires understanding the optimizer.** Naive `MAX(id)+1` or `setval` formulas can fail with shared sequences/pooled allocation.
13. **Rolling deployments require generator compatibility.** Two app versions must never accidentally allocate IDs from uncoordinated sequences/ranges.
14. **Hibernate `validate` is not a complete audit of database objects.** Combine migrations, catalog assertions, and runtime tests.
15. **Testcontainers on the exact production database** is where sequences, generated IDs, naming, migrations, permissions, and concurrency are verified.

When upgrading Hibernate or Spring Boot, treat identifier generation and naming strategies as part of **a schema contract shared across multiple application versions**. Verify generators, optimizers, sequence state, physical object names, and migration paths before deploying. A mapping that compiles cleanly is not enough; the new application must generate unique IDs over legacy data, call the right sequence in the right schema, and read/write the exact table/column names provided by the real database.
